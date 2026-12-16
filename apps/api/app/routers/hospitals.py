from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_actor_context
from app.core.chaos import set_chaos_switch
from app.core.ws import ws_manager
from app.db.models import Hospital, Incident
from app.db.redis_client import redis_store
from app.db.seed import sync_hospital_ttl
from app.db.session import get_db
from app.services.hospital_truth import get_live_hospital_capability, select_best_hospital
from app.core.fsm import transition_incident

router = APIRouter(prefix="/api/v1/hospitals", tags=["hospitals"])


class HospitalCapabilityUpdate(BaseModel):
    ct_scan_active: bool
    blood_bank_active: bool
    anesthetist_on_duty: bool
    icu_beds_available: int
    er_load_pct: int = 35


@router.get("")
async def list_hospitals(actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Hospital).order_by(Hospital.district, Hospital.name))).scalars().all()
    if actor["role"] == "HOSPITAL_ER": rows = [h for h in rows if h.id == actor.get("facility_id")]
    items = [await get_live_hospital_capability(h) for h in rows]
    return {"hospitals": items}


@router.post("/{hospital_id}/capabilities")
async def update_capabilities(
    hospital_id: str,
    payload: HospitalCapabilityUpdate,
    db: AsyncSession = Depends(get_db),
):
    hosp = await db.get(Hospital, hospital_id)
    if not hosp:
        raise HTTPException(status_code=404, detail="Hospital not found")

    hosp.ct_scan_active = payload.ct_scan_active
    hosp.blood_bank_active = payload.blood_bank_active
    hosp.anesthetist_on_duty = payload.anesthetist_on_duty
    hosp.icu_beds_available = max(0, payload.icu_beds_available)
    hosp.er_load_pct = max(0, min(100, payload.er_load_pct))
    hosp.last_verified_at = datetime.now(timezone.utc)

    # Clear Chaos close_bhadrak_icu if DHH Bhadrak is explicitly re-opened
    if hospital_id == "HOSP-BHD-DHH":
        await set_chaos_switch(
            "close_bhadrak_icu",
            not (payload.anesthetist_on_duty and payload.icu_beds_available > 0),
        )

    await sync_hospital_ttl(hosp)

    # Re-evaluate any active ER_LOCKED incident currently pointed to this hospital if it lost capability
    rerouted: list[str] = []
    live_cap = await get_live_hospital_capability(hosp)
    if not live_cap["ttl_valid"] or not (hosp.ct_scan_active and hosp.anesthetist_on_duty and hosp.icu_beds_available >= 1):
        active_incs = (
            await db.execute(
                select(Incident).where(
                    Incident.locked_hospital_id == hospital_id,
                    Incident.state.in_(["ER_LOCKED", "AMBULANCE_ENROUTE"]),
                )
            )
        ).scalars().all()
        for inc in active_incs:
            res = await select_best_hospital(
                db, crash_lat=inc.lat, crash_lng=inc.lng, trauma_type=inc.trauma_type, gcs_score=inc.gcs_score
            )
            sel = res["selected"]
            if not sel:
                inc.locked_hospital_id = None
                inc.route_polyline = []
                inc.route_eta_min = 0
                inc.routing_notes = ["Awaiting explicit Auto-IVR confirmation; previous ER lost capability"]
                await ws_manager.broadcast("AUTO_IVR_REQUIRED", {"incident_id": inc.id, "candidates": [r["hospital_id"] for r in res["rejected"]]})
                continue
            inc.locked_hospital_id = sel["hospital_id"]
            inc.route_eta_min = sel["eta_min"]
            inc.route_source = sel["source"]
            inc.route_polyline = sel["polyline"]
            msg = f"Auto-rerouted from {hosp.name} -> {sel['name']} via 10s Auto-IVR"
            inc.routing_notes = [f"REJECTED {r['name']}: {', '.join(r['rejected_reasons'])}" for r in res["rejected"]] + [msg]
            await transition_incident(db, inc, "ER_LOCKED", actor="TRUTH_ENGINE", message=msg, force=True)
            rerouted.append(inc.id)
            await ws_manager.broadcast("ER_PRE_ARRIVAL_ALARM", {"incident_id":inc.id,"case_code":inc.case_code,
                "hospital_id":sel["hospital_id"],"hospital_name":sel["name"],"eta_min":sel["eta_min"],
                "trauma_type":inc.trauma_type,"auto_ivr_triggered":True})

    await db.commit()
    cap = await get_live_hospital_capability(hosp)
    await ws_manager.broadcast("HOSPITAL_STATUS_CHANGED", {"hospital": cap, "rerouted_incidents": rerouted})
    return {"hospital": cap, "rerouted_incidents": rerouted}


@router.post("/{hospital_id}/expire-ttl")
async def simulate_ttl_expiry(hospital_id: str, db: AsyncSession = Depends(get_db)):
    hosp = await db.get(Hospital, hospital_id)
    if not hosp:
        raise HTTPException(status_code=404, detail="Hospital not found")
    await redis_store.delete(f"hosp:status:{hospital_id}")
    cap = await get_live_hospital_capability(hosp)
    await ws_manager.broadcast("HOSPITAL_TTL_EXPIRED", {"hospital": cap})
    return {"hospital": cap}


@router.post("/{hospital_id}/ivr-confirm")
async def confirm_via_auto_ivr(hospital_id: str, db: AsyncSession = Depends(get_db)):
    hosp = await db.get(Hospital, hospital_id)
    if not hosp:
        raise HTTPException(status_code=404, detail="Hospital not found")
    # Explicit nurse confirmation, never an automatic assumption of readiness.
    hosp.ct_scan_active = True
    hosp.blood_bank_active = True
    hosp.anesthetist_on_duty = True
    hosp.icu_beds_available = max(1, hosp.icu_beds_available)
    hosp.last_verified_at = datetime.now(timezone.utc)
    if hospital_id == "HOSP-BHD-DHH": await set_chaos_switch("close_bhadrak_icu", False)
    await sync_hospital_ttl(hosp)
    pending = (await db.execute(select(Incident).where(Incident.locked_hospital_id.is_(None), Incident.pm_rahat_admitted.is_(False)))).scalars().all()
    for inc in pending:
        result = await select_best_hospital(db, inc.lat, inc.lng, inc.trauma_type, inc.gcs_score)
        selected = result["selected"]
        if selected:
            inc.locked_hospital_id = selected["hospital_id"]
            inc.route_eta_min = selected["eta_min"]
            inc.route_polyline = selected["polyline"]
            inc.route_source = selected["source"]
            await transition_incident(db, inc, "ER_LOCKED", actor="ER_IVR_CONFIRMED", message=f"Explicit ER readiness confirmation: {selected['name']}", force=True)
    await db.commit()
    cap = await get_live_hospital_capability(hosp)
    await ws_manager.broadcast("AUTO_IVR_CONFIRMED", {"hospital": cap})
    return {"confirmed": True, "channel": "10S_AUTO_IVR", "hospital": cap}


@router.post("/{hospital_id}/toggle")
async def toggle_hospital(hospital_id: str, payload: HospitalCapabilityUpdate, db: AsyncSession = Depends(get_db)):
    return await update_capabilities(hospital_id, payload, db)
