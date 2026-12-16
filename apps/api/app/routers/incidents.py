from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_actor_context, check_incident_scope
from app.core.crypto import build_qr_png_base64, generate_rah_veer_pdf_bytes, sign_payload
from app.core.fsm import transition_incident
from app.core.ws import ws_manager
from app.db.models import (
    AmbulanceUnit,
    Hospital,
    Incident,
    IncidentTimelineEvent,
    RahVeerReceipt,
    MutationReceipt,
    RakshakResponder,
)
from app.db.redis_client import redis_store
from app.db.session import get_db
from app.services.abdm import verify_hfr_facility
from app.services.edar_sla import ensure_edar_draft_and_outbox
from app.services.hospital_truth import select_best_hospital
from app.services.outbox import process_outbox_batch

router = APIRouter(prefix="/api/v1", tags=["incidents"])


class VitalsUpdateRequest(BaseModel):
    mutation_id: str | None = Field(default=None, max_length=80)
    trauma_type: Literal["HEAD", "BLEEDING", "POLYTRAUMA", "GENERAL"] = "HEAD"
    gcs_score: int = Field(default=7, ge=3, le=15)
    bp: str = "92/60"
    spo2: int = Field(default=91, ge=0, le=100)
    hospital_rating: float | None = Field(default=None, ge=1, le=5)
    notes: str = ""


class ClinicalOverrideRequest(BaseModel):
    target_hospital_id: str | None = None
    reason: str = "Patient destabilized — 108 Crew Clinical Override"


class RahVeerIssueRequest(BaseModel):
    handover_token: str
    responder_name: str = ""
    responder_phone: str = ""


async def _serialize_incident(db: AsyncSession, inc: Incident) -> dict:
    hospital = await db.get(Hospital, inc.locked_hospital_id) if inc.locked_hospital_id else None
    ambulance = await db.get(AmbulanceUnit, inc.assigned_ambulance_id) if inc.assigned_ambulance_id else None
    rakshak = await db.get(RakshakResponder, inc.assigned_rakshak_id) if inc.assigned_rakshak_id else None
    events = (
        await db.execute(
            select(IncidentTimelineEvent)
            .where(IncidentTimelineEvent.incident_id == inc.id)
            .order_by(IncidentTimelineEvent.id.asc())
        )
    ).scalars().all()
    pings = await redis_store.get_json(f"rakshak:pings:{inc.id}")
    receipts = (
        await db.execute(select(RahVeerReceipt).where(RahVeerReceipt.incident_id == inc.id))
    ).scalars().all()

    return {
        "id": inc.id,
        "case_code": inc.case_code,
        "source": inc.source,
        "device_id": inc.device_id,
        "district": inc.district,
        "lat": inc.lat,
        "lng": inc.lng,
        "mappls_eloc": inc.mappls_eloc,
        "g_force": inc.g_force,
        "trauma_type": inc.trauma_type,
        "gcs_score": inc.gcs_score,
        "victim_count": inc.victim_count,
        "state": inc.state,
        "voice_transcript": inc.voice_transcript,
        "voice_ai_bypassed": inc.voice_ai_bypassed,
        "route_eta_min": inc.route_eta_min,
        "route_source": inc.route_source,
        "route_polyline": inc.route_polyline,
        "routing_notes": inc.routing_notes,
        "pm_rahat_admitted": inc.pm_rahat_admitted,
        "pm_rahat_amount_inr": inc.pm_rahat_amount_inr,
        "created_at": inc.created_at.isoformat() if inc.created_at else None,
        "hospital": {
            "id": hospital.id,
            "name": hospital.name,
            "tier": hospital.tier,
            "lat": hospital.lat,
            "lng": hospital.lng,
            "mappls_eloc": hospital.mappls_eloc,
            "abdm_hfr_id": hospital.abdm_hfr_id,
        }
        if hospital
        else None,
        "ambulance": {
            "id": ambulance.id,
            "call_sign": ambulance.call_sign,
            "lat": ambulance.lat,
            "lng": ambulance.lng,
            "status": ambulance.status,
        }
        if ambulance
        else None,
        "assigned_rakshak": {
            "id": rakshak.id,
            "full_name": rakshak.full_name,
            "phone": rakshak.phone,
        }
        if rakshak
        else None,
        "rakshak_pings": pings.get("pings", []) if pings else [],
        "rah_veer_receipts": [
            {
                "id": r.id,
                "responder_name": r.responder_name,
                "reward_amount_inr": r.reward_amount_inr,
                "qr_signature": r.qr_signature,
                "pdf_url": f"/api/v1/rah-veer/{r.id}/pdf",
            }
            for r in receipts
        ],
        "timeline": [
            {
                "id": e.id,
                "stage": e.stage,
                "actor": e.actor,
                "message": e.message,
                "meta": e.meta,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ],
    }


@router.get("/incidents")
async def list_incidents(actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Incident).order_by(desc(Incident.created_at)).limit(25))).scalars().all()
    visible = []
    for inc in rows:
        try: check_incident_scope(actor, inc)
        except HTTPException: continue
        visible.append(await _serialize_incident(db, inc))
    return {"incidents": visible}


@router.get("/incidents/{incident_id}")
async def get_incident(incident_id: str, actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    inc = await db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    check_incident_scope(actor, inc)
    return await _serialize_incident(db, inc)


@router.post("/incidents/{incident_id}/vitals")
async def update_vitals(
    incident_id: str,
    payload: VitalsUpdateRequest,
    actor: dict = Depends(get_actor_context),
    db: AsyncSession = Depends(get_db),
):
    inc = await db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    check_incident_scope(actor, inc)

    if payload.mutation_id:
        previous = await db.get(MutationReceipt, payload.mutation_id)
        if previous:
            if previous.incident_id != inc.id: raise HTTPException(409, "Mutation already used for a different incident")
            return await _serialize_incident(db, inc)
        db.add(MutationReceipt(id=payload.mutation_id, incident_id=inc.id))
    inc.trauma_type = payload.trauma_type
    inc.gcs_score = payload.gcs_score

    if payload.hospital_rating is not None and inc.locked_hospital_id:
        hosp = await db.get(Hospital, inc.locked_hospital_id)
        if hosp:
            hosp.crew_rating_avg = round((hosp.crew_rating_avg * 0.7) + (payload.hospital_rating * 0.3), 2)

    await transition_incident(
        db,
        inc,
        inc.state,
        actor=actor["actor"],
        message=f"108 Crew vitals synced: {payload.trauma_type} | GCS={payload.gcs_score} | BP={payload.bp} | SpO2={payload.spo2}%",
        meta=payload.model_dump(),
        force=True,
    )
    await db.commit()
    await ws_manager.broadcast("VITALS_SYNCED", {"incident_id": inc.id, "vitals": payload.model_dump()})
    return await _serialize_incident(db, inc)


@router.post("/incidents/{incident_id}/reroute")
async def clinical_override_reroute(
    incident_id: str,
    payload: ClinicalOverrideRequest,
    actor: dict = Depends(get_actor_context),
    db: AsyncSession = Depends(get_db),
):
    inc = await db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    check_incident_scope(actor, inc)

    if inc.pm_rahat_admitted: raise HTTPException(409, "This case has already been handed over")
    if payload.target_hospital_id:
        hosp = await db.get(Hospital, payload.target_hospital_id)
        if not hosp:
            raise HTTPException(status_code=404, detail="Target hospital not found")
        from app.services.routing import compute_route_eta
        route = await compute_route_eta(inc.lat, inc.lng, hosp.lat, hosp.lng)
        inc.route_eta_min, inc.route_source, inc.route_polyline = route["eta_min"], route["source"], route["polyline"]
        inc.locked_hospital_id = hosp.id
        msg = f"108 Crew Clinical Override -> Diverted to {hosp.name} ({payload.reason})"
        inc.routing_notes = list(inc.routing_notes or []) + [msg]
        await transition_incident(db, inc, "ER_LOCKED", actor=actor["actor"], message=msg, force=True)
    else:
        routing = await select_best_hospital(
            db, crash_lat=inc.lat, crash_lng=inc.lng, trauma_type=inc.trauma_type, gcs_score=inc.gcs_score
        )
        sel = routing["selected"]
        if not sel: raise HTTPException(409, "No verified ER; request Auto-IVR confirmation")
        inc.locked_hospital_id = sel["hospital_id"]
        inc.route_eta_min = sel["eta_min"]
        inc.route_source = sel["source"]
        inc.route_polyline = sel["polyline"]
        msg = f"Re-routed to {sel['name']} (ETA {sel['eta_min']}m via {sel['source']})"
        inc.routing_notes = [f"REJECTED {r['name']}: {', '.join(r['rejected_reasons'])}" for r in routing["rejected"]] + [msg]
        await transition_incident(db, inc, "ER_LOCKED", actor=actor["actor"], message=msg, force=True)

    await db.commit()
    serialized = await _serialize_incident(db, inc)
    await ws_manager.broadcast("INCIDENT_REROUTED", serialized)
    await ws_manager.broadcast("ER_PRE_ARRIVAL_ALARM", {"incident_id": inc.id, "case_code": inc.case_code,
        "hospital_id": inc.locked_hospital_id, "hospital_name": serialized["hospital"]["name"],
        "eta_min": inc.route_eta_min, "trauma_type": inc.trauma_type, "auto_ivr_triggered": False})
    return serialized


@router.post("/incidents/{incident_id}/handover")
@router.post("/incidents/{incident_id}/admit")
async def admit_pm_rahat(
    incident_id: str,
    actor: dict = Depends(get_actor_context),
    db: AsyncSession = Depends(get_db),
):
    inc = await db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    check_incident_scope(actor, inc)

    if not inc.locked_hospital_id:
        raise HTTPException(409, "Confirm an ER before admitting")
    if inc.pm_rahat_admitted:
        return {"incident": await _serialize_incident(db, inc), "already_admitted": True}
    hosp = await db.get(Hospital, inc.locked_hospital_id) if inc.locked_hospital_id else None
    abdm_res = await verify_hfr_facility(hosp.abdm_hfr_id if hosp else "", hosp.name if hosp else "Trauma ER")

    inc.pm_rahat_admitted = True
    await transition_incident(
        db,
        inc,
        "ADMITTED",
        actor=actor["actor"],
        message=f"Cashless ₹1,50,000 PM-RAHAT Admission locked at {hosp.name if hosp else 'ER'} (ABDM HFR {abdm_res['abdm_hfr_id']})",
        meta=abdm_res,
        force=True,
    )

    edar = await ensure_edar_draft_and_outbox(db, inc, hosp)
    await transition_incident(
        db,
        inc,
        "EDAR_DRAFTED",
        actor="OUTBOX_ENGINE",
        message=f"Auto-filled e-DAR Draft {edar.id} created for {edar.police_station} (0h IIC SLA started)",
        force=True,
    )

    if inc.assigned_ambulance_id:
        amb = await db.get(AmbulanceUnit, inc.assigned_ambulance_id)
        if amb:
            amb.status = "AVAILABLE"
            amb.active_incident_id = None

    await db.commit()
    outbox_res = await process_outbox_batch(db)
    serialized = await _serialize_incident(db, inc)
    await ws_manager.broadcast("ER_ADMITTED", {"incident": serialized, "edar_id": edar.id, "outbox": outbox_res})
    return {"incident": serialized, "abdm": abdm_res, "edar_id": edar.id, "outbox": outbox_res}


@router.post("/incidents/{incident_id}/rah-veer")
async def issue_rah_veer(
    incident_id: str,
    payload: RahVeerIssueRequest,
    actor: dict = Depends(get_actor_context),
    db: AsyncSession = Depends(get_db),
):
    inc = await db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    check_incident_scope(actor, inc)

    import jwt
    from app.config import get_settings
    try:
        handover = jwt.decode(payload.handover_token.removeprefix("PRANASETU-HANDOVER|"), get_settings().secret_key, algorithms=["HS256"])
        if handover.get("role") != "HANDOVER" or handover.get("incident_id") != inc.id or handover.get("sub") != inc.assigned_rakshak_id: raise ValueError()
    except Exception: raise HTTPException(401, "Invalid, expired or mismatched handover QR")
    if not inc.pm_rahat_admitted:
        raise HTTPException(409, "Admit the patient and verify handover before issuing proof")
    existing = (await db.execute(select(RahVeerReceipt).where(RahVeerReceipt.incident_id == inc.id))).scalars().first()
    if existing:
        return {"receipt_id": existing.id, "incident_id": inc.id, "responder_name": existing.responder_name,
                "reward_amount_inr": 25000, "qr_signature": existing.qr_signature,
                "qr_png_base64": build_qr_png_base64(f"PRANASETU-RAHVEER|{existing.id}|{existing.qr_signature}"),
                "pdf_url": f"/api/v1/rah-veer/{existing.id}/pdf"}
    hosp = await db.get(Hospital, inc.locked_hospital_id) if inc.locked_hospital_id else None
    responder_name = payload.responder_name
    responder_phone = payload.responder_phone
    if inc.assigned_rakshak_id:
        rak = await db.get(RakshakResponder, inc.assigned_rakshak_id)
        if rak:
            responder_name = rak.full_name
            responder_phone = rak.phone

    qr_payload = {
        "incident_id": inc.id,
        "case_code": inc.case_code,
        "responder_name": responder_name,
        "responder_phone": responder_phone,
        "hospital_id": hosp.id if hosp else "HOSP-BHD-PVT1",
        "reward_amount_inr": 25000,
    }
    signature = sign_payload(qr_payload)

    receipt = RahVeerReceipt(
        incident_id=inc.id,
        responder_name=responder_name,
        responder_phone=responder_phone,
        hospital_id=hosp.id if hosp else "HOSP-BHD-PVT1",
        reward_amount_inr=25000,
        qr_signature=signature,
        qr_payload=qr_payload,
    )
    db.add(receipt)
    await transition_incident(
        db,
        inc,
        inc.state,
        actor="ER_QR_SCANNER",
        message=f"Issued Signed ₹25,000 Rah-Veer Receipt {receipt.id} to {responder_name}",
        force=True,
    )
    await db.commit()
    await db.refresh(receipt)

    qr_png_b64 = build_qr_png_base64(f"PRANASETU-RAHVEER|{receipt.id}|{signature}")
    await ws_manager.broadcast(
        "RAH_VEER_ISSUED",
        {"receipt_id": receipt.id, "incident_id": inc.id, "responder_name": responder_name},
    )
    return {
        "receipt_id": receipt.id,
        "incident_id": inc.id,
        "case_code": inc.case_code,
        "responder_name": responder_name,
        "reward_amount_inr": 25000,
        "qr_signature": signature,
        "qr_png_base64": qr_png_b64,
        "pdf_url": f"/api/v1/rah-veer/{receipt.id}/pdf",
    }


@router.get("/rah-veer/{receipt_id}/pdf")
async def download_rah_veer_pdf(receipt_id: str, actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    receipt = await db.get(RahVeerReceipt, receipt_id)
    if not receipt:
        raise HTTPException(status_code=404, detail="Rah-Veer receipt not found")
    inc = await db.get(Incident, receipt.incident_id)
    if inc: check_incident_scope(actor, inc)
    hosp = await db.get(Hospital, receipt.hospital_id)
    pdf_bytes = generate_rah_veer_pdf_bytes(
        receipt_id=receipt.id,
        incident_code=inc.case_code if inc else receipt.incident_id,
        responder_name=receipt.responder_name,
        responder_phone=receipt.responder_phone,
        hospital_name=hosp.name if hosp else receipt.hospital_id,
        district=inc.district if inc else "Bhadrak",
        signature=receipt.qr_signature,
        qr_payload=receipt.qr_payload,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="RahVeer_{receipt.id}.pdf"'},
    )


class DispatchRequest(BaseModel):
    unit_id: str
    reason: str = Field(min_length=3, max_length=300)

@router.post("/incidents/{incident_id}/dispatch")
async def assign_ambulance(incident_id: str, payload: DispatchRequest, actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    if actor["role"] not in {"DISPATCHER", "STATE_ADMIN"}: raise HTTPException(403, "Dispatcher authority required")
    inc = await db.get(Incident, incident_id, with_for_update=True)
    if not inc: raise HTTPException(404, "Incident not found")
    check_incident_scope(actor, inc)
    if inc.pm_rahat_admitted: raise HTTPException(409, "Already admitted")
    unit = await db.get(AmbulanceUnit, payload.unit_id, with_for_update=True)
    if not unit or unit.status != "AVAILABLE": raise HTTPException(409, "Unit unavailable")
    if inc.assigned_ambulance_id:
        old = await db.get(AmbulanceUnit, inc.assigned_ambulance_id)
        if old and old.active_incident_id == inc.id: old.status, old.active_incident_id = "AVAILABLE", None
    unit.status, unit.active_incident_id = "ENROUTE", inc.id
    inc.assigned_ambulance_id = unit.id
    await transition_incident(db, inc, inc.state, actor=actor["actor"], message=f"Dispatcher assigned {unit.call_sign}: {payload.reason}", force=True)
    await db.commit()
    await ws_manager.broadcast("DISPATCH_CHANGED", {"incident_id": inc.id})
    return await _serialize_incident(db, inc)

@router.post("/incidents/{incident_id}/road-blocked")
async def road_blocked(incident_id: str, actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    inc = await db.get(Incident, incident_id)
    if not inc: raise HTTPException(404, "Incident not found")
    check_incident_scope(actor, inc)
    await transition_incident(db, inc, inc.state, actor=actor["actor"], message="Crew reported road blocked: dispatcher notified; clinical diversion available", force=True)
    await db.commit()
    await ws_manager.broadcast("ROAD_BLOCKED", {"incident_id": inc.id})
    return {"reported": True, "action": "DISPATCHER_REVIEW_REQUIRED"}
