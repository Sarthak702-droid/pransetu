from datetime import datetime, timezone
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.chaos import get_chaos_state
from app.core.crypto import sign_payload
from app.db.models import EdarRecord, Hospital, Incident, OutboxEvent
from app.db.redis_client import RedisStore, redis_store

POLICE_STATIONS = {
    "Bhadrak": "Bhadrak Town PS (NH-16)",
    "Cuttack": "Mangalabag Traffic PS",
    "Keonjhar": "Keonjhar Town & NH-49 PS",
    "Sundargarh": "Rourkela Plant Site PS",
    "Nuapada": "Nuapada Sadar PS",
    "Jajpur": "Panikoili Highway PS",
    "Balasore": "Soro NH-16 PS",
}


async def ensure_edar_draft_and_outbox(
    db: AsyncSession,
    incident: Incident,
    hospital: Hospital | None,
    store: RedisStore = redis_store,
) -> EdarRecord:
    """Create pre-filled Police e-DAR draft + atomic Transactional Outbox event."""
    existing_res = await db.execute(select(EdarRecord).where(EdarRecord.incident_id == incident.id))
    existing = existing_res.scalar_one_or_none()
    if existing:
        return existing

    ps_name = POLICE_STATIONS.get(incident.district, f"{incident.district} Sadar PS")
    draft_payload = {
        "case_code": incident.case_code,
        "incident_id": incident.id,
        "source": incident.source,
        "district": incident.district,
        "lat": incident.lat,
        "lng": incident.lng,
        "mappls_eloc": incident.mappls_eloc,
        "trauma_type": incident.trauma_type,
        "victim_count": incident.victim_count,
        "hospital_id": hospital.id if hospital else incident.locked_hospital_id,
        "hospital_name": hospital.name if hospital else "Pending ER Lock",
        "pm_rahat_amount_inr": incident.pm_rahat_amount_inr,
        "admitted_at": datetime.now(timezone.utc).isoformat(),
    }
    pdf_hash = sign_payload(draft_payload)

    edar = EdarRecord(
        incident_id=incident.id,
        police_station=ps_name,
        district=incident.district,
        draft_payload=draft_payload,
        sla_stage="IIC_0H",
        sla_elapsed_hours=0.0,
        tms_payout_status="PENDING",
        offline_pdf_hash=pdf_hash,
    )
    db.add(edar)

    chaos = await get_chaos_state(store)
    outbox = OutboxEvent(
        aggregate_id=incident.id,
        target="EDAR_TMS",
        payload=draft_payload,
        status="PENDING",
        retry_count=0,
        last_error="503 Govt e-DAR Server Down (Queued in Outbox)" if chaos.get("kill_edar_server") else "",
    )
    db.add(outbox)
    return edar


def apply_sla_hours(edar: EdarRecord, add_hours: float) -> EdarRecord:
    if edar.sla_stage == "VERIFIED":
        return edar
    edar.sla_elapsed_hours = round(edar.sla_elapsed_hours + add_hours, 2)
    if edar.sla_elapsed_hours >= 18.0:
        edar.sla_stage = "SP_18H"
    elif edar.sla_elapsed_hours >= 12.0:
        edar.sla_stage = "SDPO_12H"
    else:
        edar.sla_stage = "IIC_0H"
    return edar


async def get_collector_scorecard(db: AsyncSession, store: RedisStore = redis_store) -> dict[str, Any]:
    """
    Monthly District Lethality Scorecard (Zero raw PII — aggregated telemetry only).
    """
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    incidents = list((await db.execute(select(Incident).where(Incident.created_at >= month_start))).scalars().all())
    edars = list((await db.execute(select(EdarRecord).where(EdarRecord.sla_started_at >= month_start))).scalars().all())
    hospitals = list((await db.execute(select(Hospital))).scalars().all())
    chaos = await get_chaos_state(store)

    by_district: dict[str, dict[str, Any]] = {}
    for inc in incidents:
        d = by_district.setdefault(
            inc.district,
            {
                "district": inc.district,
                "live_incidents": 0,
                "avg_eta_min": 0.0,
                "eta_samples": 0,
                "pm_rahat_admitted": 0,
                "edar_verified": 0,
                "sla_breaches_18h": 0,
                "closed_icu_flags": 0,
            },
        )
        d["live_incidents"] += 1
        if inc.route_eta_min > 0:
            d["avg_eta_min"] += inc.route_eta_min
            d["eta_samples"] += 1
        if inc.pm_rahat_admitted:
            d["pm_rahat_admitted"] += 1

    for e in edars:
        d = by_district.setdefault(
            e.district,
            {
                "district": e.district,
                "live_incidents": 0,
                "avg_eta_min": 0.0,
                "eta_samples": 0,
                "pm_rahat_admitted": 0,
                "edar_verified": 0,
                "sla_breaches_18h": 0,
                "closed_icu_flags": 0,
            },
        )
        if e.sla_stage == "VERIFIED":
            d["edar_verified"] += 1
        if e.sla_stage == "SP_18H":
            d["sla_breaches_18h"] += 1

    for h in hospitals:
        anesth = h.anesthetist_on_duty
        icu = h.icu_beds_available
        if h.id == "HOSP-BHD-DHH" and chaos.get("close_bhadrak_icu"):
            anesth = False
            icu = 0
        if not anesth or icu < 1:
            d = by_district.setdefault(
                h.district,
                {
                    "district": h.district,
                    "live_incidents": 0,
                    "avg_eta_min": 0.0,
                    "eta_samples": 0,
                    "pm_rahat_admitted": 0,
                    "edar_verified": 0,
                    "sla_breaches_18h": 0,
                    "closed_icu_flags": 0,
                },
            )
            d["closed_icu_flags"] += 1

    rows = []
    for d in by_district.values():
        if d["eta_samples"] > 0:
            d["avg_eta_min"] = round(d["avg_eta_min"] / d["eta_samples"], 1)
        del d["eta_samples"]
        rows.append(d)

    return {
        "period": now.strftime("%Y-%m"),
        "baseline_source": "User-provided PRD; contextual figures, not measured by this system",
        "baseline_state_lethality_2025": 50.7,
        "baseline_state_lethality_2026_ytd": 52.1,
        "india_avg_lethality": 36.7,
        "nuapada_peak_lethality": 83.6,
        "idle_dmf_eligible_cr": 10843.24,
        "road_safety_fund_cr": 86.0,
        "districts": rows,
    }


async def tick_sla(db: AsyncSession):
    now = datetime.now(timezone.utc)
    records = (await db.execute(select(EdarRecord).where(EdarRecord.verified_at.is_(None)))).scalars().all()
    for row in records:
        started = row.sla_started_at
        if started.tzinfo is None: started = started.replace(tzinfo=timezone.utc)
        elapsed = max(0, (now - started).total_seconds() / 3600)
        if elapsed > row.sla_elapsed_hours: apply_sla_hours(row, elapsed - row.sla_elapsed_hours)
    await db.commit()
