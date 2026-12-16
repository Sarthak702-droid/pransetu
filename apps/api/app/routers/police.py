from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_actor_context
from app.core.crypto import generate_offline_edar_pdf_bytes
from app.core.fsm import transition_incident
from app.core.ws import ws_manager
from app.db.models import EdarRecord, Incident, OutboxEvent
from app.db.session import get_db
from app.services.edar_sla import apply_sla_hours, get_collector_scorecard
from app.services.outbox import get_circuit_status, process_outbox_batch

router = APIRouter(prefix="/api/v1/police", tags=["police"])


class FastForwardRequest(BaseModel):
    add_hours: float = Field(default=6.0, ge=0, le=720)


@router.get("/edar")
async def list_edar_records(actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(EdarRecord).order_by(desc(EdarRecord.sla_started_at)))).scalars().all()
    outbox_rows = (await db.execute(select(OutboxEvent).order_by(desc(OutboxEvent.created_at)))).scalars().all()
    outbox_by_inc = {}
    for o in outbox_rows: outbox_by_inc.setdefault(o.aggregate_id, o)
    circuit = await get_circuit_status()

    items = []
    for r in rows:
        if actor["role"] != "STATE_ADMIN" and r.district != actor["district"]: continue
        ob = outbox_by_inc.get(r.incident_id)
        items.append(
            {
                "id": r.id,
                "incident_id": r.incident_id,
                "police_station": r.police_station,
                "district": r.district,
                "draft_payload": r.draft_payload,
                "sla_stage": r.sla_stage,
                "sla_elapsed_hours": r.sla_elapsed_hours,
                "sla_started_at": r.sla_started_at.isoformat() if r.sla_started_at else None,
                "verified_at": r.verified_at.isoformat() if r.verified_at else None,
                "verified_by": r.verified_by,
                "tms_payout_status": r.tms_payout_status,
                "payout_due_at": (r.verified_at + timedelta(days=10)).isoformat() if r.verified_at else None,
                "offline_pdf_url": f"/api/v1/police/edar/{r.id}/offline-pdf",
                "outbox": {
                    "id": ob.id,
                    "status": ob.status,
                    "retry_count": ob.retry_count,
                    "last_error": ob.last_error,
                }
                if ob
                else None,
            }
        )

    return {"circuit": circuit, "records": items}


@router.post("/edar/{edar_id}/verify")
async def verify_edar_1click(
    edar_id: str,
    actor: dict = Depends(get_actor_context),
    db: AsyncSession = Depends(get_db),
):
    edar = await db.get(EdarRecord, edar_id)
    if not edar:
        raise HTTPException(status_code=404, detail="e-DAR record not found")
    if actor["role"] != "STATE_ADMIN" and edar.district != actor["district"]:
        raise HTTPException(403, "Outside your police jurisdiction")

    if edar.verified_at:
        return {"verified": True, "edar_id": edar.id, "tms_payout_status": edar.tms_payout_status}
    edar.sla_stage = "VERIFIED"
    edar.verified_at = datetime.now(timezone.utc)
    edar.verified_by = actor["actor"]
    edar.tms_payout_status = "QUEUED"
    db.add(OutboxEvent(aggregate_id=edar.incident_id, target="TMS", payload={**edar.draft_payload, "verified_by": actor["actor"]}))

    inc = await db.get(Incident, edar.incident_id)
    if inc:
        await transition_incident(
            db,
            inc,
            "VERIFIED",
            actor=f"POLICE:{actor['actor']}",
            message=f"Police 1-Click Verification completed ({edar.police_station}). 10-Day NHA TMS 2.0 payout locked!",
            force=True,
        )

    await db.commit()
    outbox_res = await process_outbox_batch(db)
    await ws_manager.broadcast(
        "EDAR_VERIFIED",
        {"edar_id": edar.id, "incident_id": edar.incident_id, "outbox": outbox_res},
    )
    return {
        "verified": True,
        "edar_id": edar.id,
        "sla_stage": edar.sla_stage,
        "tms_payout_status": edar.tms_payout_status,
        "outbox": outbox_res,
    }


@router.post("/edar/{edar_id}/fast-forward")
async def fast_forward_sla(
    edar_id: str,
    payload: FastForwardRequest,
    actor: dict = Depends(get_actor_context),
    db: AsyncSession = Depends(get_db),
):
    edar = await db.get(EdarRecord, edar_id)
    if not edar:
        raise HTTPException(status_code=404, detail="e-DAR record not found")
    if actor["role"] != "STATE_ADMIN" and edar.district != actor["district"]:
        raise HTTPException(403, "Outside your police jurisdiction")

    prev_stage = edar.sla_stage
    edar.sla_started_at -= timedelta(hours=payload.add_hours)
    apply_sla_hours(edar, payload.add_hours)
    await db.commit()

    await ws_manager.broadcast(
        "SLA_ESCALATED",
        {
            "edar_id": edar.id,
            "prev_stage": prev_stage,
            "new_stage": edar.sla_stage,
            "elapsed_hours": edar.sla_elapsed_hours,
        },
    )
    return {
        "edar_id": edar.id,
        "prev_stage": prev_stage,
        "sla_stage": edar.sla_stage,
        "sla_elapsed_hours": edar.sla_elapsed_hours,
    }


@router.get("/edar/{edar_id}/offline-pdf")
async def download_offline_edar_pdf(edar_id: str, actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    edar = await db.get(EdarRecord, edar_id)
    if not edar:
        raise HTTPException(status_code=404, detail="e-DAR record not found")
    if actor["role"] != "STATE_ADMIN" and edar.district != actor["district"]:
        raise HTTPException(403, "Outside your police jurisdiction")
    inc = await db.get(Incident, edar.incident_id)
    pdf_bytes = generate_offline_edar_pdf_bytes(
        edar_id=edar.id,
        incident_code=inc.case_code if inc else edar.incident_id,
        district=edar.district,
        police_station=edar.police_station,
        sla_stage=edar.sla_stage,
        payload=edar.draft_payload,
        signature=edar.offline_pdf_hash,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Offline_eDAR_{edar.id}.pdf"'},
    )


@router.get("/scorecard")
async def district_lethality_scorecard(actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    result = await get_collector_scorecard(db)
    if actor["role"] != "STATE_ADMIN": result["districts"] = [d for d in result["districts"] if d["district"] == actor["district"]]
    return result
