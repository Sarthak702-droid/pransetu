import json
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_actor_context
from app.core.chaos import get_chaos_state, set_chaos_switch
from app.core.ws import ws_manager
from app.db.models import AmbulanceUnit, Hospital, OutboxEvent
from app.db.redis_client import redis_store
from app.db.session import get_db
from app.services.outbox import get_circuit_status, process_outbox_batch

router = APIRouter(tags=["chaos_and_ops"])

EPICS_PATH = Path(__file__).resolve().parents[4] / "docs" / "epics.json"


class ChaosToggleRequest(BaseModel):
    switch: str
    enabled: bool


@router.get("/api/v1/chaos")
async def read_chaos():
    return {
        "switches": await get_chaos_state(),
        "circuit": await get_circuit_status(),
    }


@router.post("/api/v1/chaos")
async def toggle_chaos(payload: ChaosToggleRequest, db: AsyncSession = Depends(get_db)):
    try:
        state = await set_chaos_switch(payload.switch, payload.enabled)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # If closing/re-opening DHH Bhadrak ICU via Chaos panel, mirror TTL status & reroute if needed
    if payload.switch == "close_bhadrak_icu":
        hosp = await db.get(Hospital, "HOSP-BHD-DHH")
        if hosp:
            hosp.anesthetist_on_duty = not payload.enabled
            hosp.icu_beds_available = 0 if payload.enabled else 4
            from app.routers.hospitals import update_capabilities, HospitalCapabilityUpdate
            await update_capabilities(hosp.id, HospitalCapabilityUpdate(ct_scan_active=hosp.ct_scan_active,
                blood_bank_active=hosp.blood_bank_active, anesthetist_on_duty=hosp.anesthetist_on_duty,
                icu_beds_available=hosp.icu_beds_available, er_load_pct=hosp.er_load_pct), db=db)

    outbox_sync = None
    if payload.switch == "kill_edar_server":
        outbox_sync = await process_outbox_batch(db, force=True)

    circuit = await get_circuit_status()
    await ws_manager.broadcast(
        "CHAOS_UPDATED",
        {"switches": state, "circuit": circuit, "outbox_sync": outbox_sync},
    )
    return {"switches": state, "circuit": circuit, "outbox_sync": outbox_sync}


@router.get("/api/v1/outbox")
async def list_outbox(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(OutboxEvent).order_by(desc(OutboxEvent.created_at)).limit(30))).scalars().all()
    return {
        "circuit": await get_circuit_status(),
        "events": [
            {
                "id": e.id,
                "aggregate_id": e.aggregate_id,
                "target": e.target,
                "status": e.status,
                "retry_count": e.retry_count,
                "last_error": e.last_error,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in rows
        ],
    }


@router.post("/api/v1/outbox/process")
async def run_outbox_now(db: AsyncSession = Depends(get_db)):
    return await process_outbox_batch(db, force=True)


@router.get("/api/v1/ambulances")
async def list_ambulances(actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(AmbulanceUnit))).scalars().all()
    if actor["role"] == "AMBULANCE_CREW": rows = [a for a in rows if a.id == actor.get("unit_id")]
    return {
        "ambulances": [
            {
                "id": a.id,
                "call_sign": a.call_sign,
                "district": a.district,
                "lat": a.lat,
                "lng": a.lng,
                "status": a.status,
                "active_incident_id": a.active_incident_id,
            }
            for a in rows
        ]
    }


@router.get("/api/v1/epics")
async def read_epics_manifest():
    if EPICS_PATH.exists():
        return json.loads(EPICS_PATH.read_text(encoding="utf-8"))
    return {"epics": []}


@router.get("/api/v1/health/modules")
async def module_health(db: AsyncSession = Depends(get_db)):
    from app.config import get_settings
    settings = get_settings()
    hosp_count = len((await db.execute(select(Hospital.id))).all())
    chaos = await get_chaos_state()
    circuit = await get_circuit_status()
    return {
        "status": "ok",
        "hospitals_seeded": hosp_count,
        "chaos": chaos,
        "circuit": circuit,
        "modules": {
            "intake_sensor_sms": "LIVE",
            "shadow_voice_ai": "BYPASSED_0MS" if chaos.get("kill_voice_ai") else ("PROVIDER_CONFIGURED" if settings.groq_api_key and settings.gemini_api_key else "SIMULATOR_NO_KEYS"),
            "mappls": "CONFIGURED_UNVERIFIED" if settings.mappls_static_key or settings.mappls_client_id else "OSRM_FALLBACK_NO_MAPPLS_KEYS",
            "whatsapp": "CONFIGURED_UNVERIFIED" if settings.whatsapp_access_token else "WHATSAPP_SMS_IVR_SIMULATOR",
            "government": "LOCAL_MOCK_NOT_NIC",
            "auth": "SIGNED_DEMO_RBAC" if settings.demo_mode else "DEMO_DISABLED",
            "cctv": "BROWSER_CV_MOTION_ANOMALY",
            "rakshak_postgis_setnx": "LIVE",
            "trauma_router_6h_ttl": "LIVE",
            "outbox_circuit_breaker": circuit["state"],
        },
    }


class GpsUpdate(BaseModel):
    lat: float
    lng: float

@router.post("/api/v1/ambulances/{unit_id}/gps")
async def update_gps(unit_id: str, payload: GpsUpdate, actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    import math
    if not math.isfinite(payload.lat) or not math.isfinite(payload.lng) or not -90<=payload.lat<=90 or not -180<=payload.lng<=180:
        raise HTTPException(422,"GPS coordinates out of range")
    if actor["role"] == "AMBULANCE_CREW" and actor.get("unit_id") != unit_id: raise HTTPException(403,"Not your unit")
    unit=await db.get(AmbulanceUnit,unit_id)
    if not unit: raise HTTPException(404,"Unit not found")
    unit.lat,unit.lng=payload.lat,payload.lng
    await db.commit()
    client=await redis_store.get_client()
    await client.geoadd("ambulances:geo",[unit.lng,unit.lat,unit.id])
    await redis_store.set_json(f"ambulance:gps:{unit.id}",{"lat":unit.lat,"lng":unit.lng},ex=120)
    await ws_manager.broadcast("AMBULANCE_GPS",{"unit_id":unit.id})
    return {"updated":True,"unit_id":unit.id}


class FlagToggle(BaseModel):
    enabled: bool

@router.post("/api/v1/chaos/{flag}")
async def toggle_flag(flag: str, payload: FlagToggle, db: AsyncSession = Depends(get_db)):
    flag = {"kill_ai": "kill_voice_ai", "kill_edar": "kill_edar_server"}.get(flag, flag)
    return await toggle_chaos(ChaosToggleRequest(switch=flag, enabled=payload.enabled), db)
