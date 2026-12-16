import asyncio
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.chaos import get_chaos_state
from app.db.models import Hospital
from app.db.redis_client import RedisStore, redis_store
from app.services.routing import compute_route_eta, haversine_km


async def get_live_hospital_capability(
    hospital: Hospital, store: RedisStore = redis_store
) -> dict[str, Any]:
    """
    3-Layer Hospital Truth Engine:
    Checks 6-hour Redis TTL (`hosp:status:{hospital_id}`) plus Chaos ICU switch.
    """
    chaos = await get_chaos_state(store)
    key = f"hosp:status:{hospital.id}"
    cached = await store.get_json(key)
    ttl_sec = await store.ttl(key)
    approval = await store.get_json(f"hospital:approval:{hospital.id}")
    approved = approval is None or approval.get("approved", True)
    ttl_valid = cached is not None and ttl_sec > 0 and approved

    ct = bool(cached.get("ct_scan_active", hospital.ct_scan_active)) if cached else hospital.ct_scan_active
    blood = bool(cached.get("blood_bank_active", hospital.blood_bank_active)) if cached else hospital.blood_bank_active
    anesth = bool(cached.get("anesthetist_on_duty", hospital.anesthetist_on_duty)) if cached else hospital.anesthetist_on_duty
    icu = int(cached.get("icu_beds_available", hospital.icu_beds_available)) if cached else hospital.icu_beds_available
    er_load = int(cached.get("er_load_pct", hospital.er_load_pct)) if cached else hospital.er_load_pct

    # Chaos switch specifically simulates closed DHH Bhadrak ICU / absent anesthetist
    if hospital.id == "HOSP-BHD-DHH" and chaos.get("close_bhadrak_icu"):
        anesth = False
        icu = 0

    return {
        "hospital_id": hospital.id,
        "name": hospital.name,
        "district": hospital.district,
        "tier": hospital.tier,
        "lat": hospital.lat,
        "lng": hospital.lng,
        "mappls_eloc": hospital.mappls_eloc,
        "phone": hospital.phone,
        "approved": approved,
        "ttl_valid": ttl_valid,
        "ttl_remaining_sec": max(0, ttl_sec),
        "ct_scan_active": ct,
        "blood_bank_active": blood,
        "anesthetist_on_duty": anesth,
        "icu_beds_available": icu,
        "er_load_pct": er_load,
        "pm_rahat_empanelled": hospital.pm_rahat_empanelled,
        "crew_rating_avg": hospital.crew_rating_avg,
    }


def compute_trauma_score(
    eta_min: float,
    capability_match: float,
    pm_rahat_empanelled: bool,
    er_load_pct: int,
) -> float:
    """
    Deterministic Auditable Scoring Formula (PRD Section 8):
    Score(H) = 0.50 * (1 / eta_min) + 0.25 * capability_match + 0.15 * pm_rahat_empanelled + 0.10 * er_load_free
    """
    eta_term = 0.50 * (1.0 / max(1.0, eta_min))
    cap_term = 0.25 * capability_match
    pm_term = 0.15 * (1.0 if pm_rahat_empanelled else 0.0)
    load_free = max(0.0, min(1.0, (100 - er_load_pct) / 100.0))
    load_term = 0.10 * load_free
    return round(eta_term + cap_term + pm_term + load_term, 4)


async def select_best_hospital(
    db: AsyncSession,
    crash_lat: float,
    crash_lng: float,
    trauma_type: str = "HEAD",
    gcs_score: int = 7,
    store: RedisStore = redis_store,
) -> dict[str, Any]:
    res = await db.execute(select(Hospital))
    hospitals = list(res.scalars().all())

    # Sort spatially by straight-line first, compute live ETA for top 6 closest hospitals
    hospitals.sort(key=lambda h: haversine_km(crash_lat, crash_lng, h.lat, h.lng))
    candidates = hospitals[:6]

    requires_full_trauma = trauma_type.upper() in {"HEAD", "POLYTRAUMA"} or gcs_score < 8
    rejected: list[dict[str, Any]] = []
    scored: list[dict[str, Any]] = []
    auto_ivr_triggered = False

    routes = await asyncio.gather(*(compute_route_eta(crash_lat, crash_lng, h.lat, h.lng, store) for h in candidates))
    for h, route in zip(candidates, routes):
        cap = await get_live_hospital_capability(h, store)
        eta_min = route["eta_min"]

        reasons: list[str] = []
        if not cap["ttl_valid"]:
            reasons.append("6H_TTL_EXPIRED")
        if requires_full_trauma:
            if not cap["ct_scan_active"]:
                reasons.append("CT_SCAN_OFF")
            if not cap["anesthetist_on_duty"]:
                reasons.append("ANESTHETIST_OFF")
            if cap["icu_beds_available"] < 1:
                reasons.append("ICU_FULL_OR_CLOSED")

        if reasons:
            auto_ivr_triggered = True
            rejected.append({**cap, **route, "rejected_reasons": reasons})
            continue

        cap_match = sum(
            [
                0.35 if cap["ct_scan_active"] else 0.0,
                0.20 if cap["blood_bank_active"] else 0.0,
                0.25 if cap["anesthetist_on_duty"] else 0.0,
                0.20 if cap["icu_beds_available"] >= 1 else 0.0,
            ]
        )
        score = compute_trauma_score(
            eta_min=eta_min,
            capability_match=cap_match,
            pm_rahat_empanelled=cap["pm_rahat_empanelled"],
            er_load_pct=cap["er_load_pct"],
        )
        scored.append({**cap, **route, "capability_match": round(cap_match, 2), "score": score})

    # A stale/closed facility is never silently promoted to ready.
    # The ER must explicitly confirm capabilities through the IVR simulation.
    scored.sort(key=lambda x: x["score"], reverse=True)
    selected = scored[0] if scored else None

    return {
        "selected": selected,
        "status": "READY" if selected else "NO_SAFE_HOSPITAL_ESCALATE",
        "ranked_candidates": scored,
        "rejected": rejected,
        "auto_ivr_triggered": auto_ivr_triggered,
    }


async def tick_hospital_truth(db: AsyncSession, store: RedisStore = redis_store):
    """Decay is operational: active routes are reconsidered after TTL expiry, not only on a click."""
    from app.db.models import Incident
    from app.core.fsm import transition_incident
    from app.core.ws import ws_manager
    incidents = (await db.execute(select(Incident).where(Incident.pm_rahat_admitted.is_(False),Incident.locked_hospital_id.is_not(None)))).scalars().all()
    for inc in incidents:
        hospital = await db.get(Hospital,inc.locked_hospital_id)
        if not hospital: continue
        cap = await get_live_hospital_capability(hospital,store)
        severe = inc.trauma_type in {"HEAD","POLYTRAUMA"} or inc.gcs_score<8
        if cap["ttl_valid"] and (not severe or (cap["ct_scan_active"] and cap["anesthetist_on_duty"] and cap["icu_beds_available"]>0)): continue
        result = await select_best_hospital(db,inc.lat,inc.lng,inc.trauma_type,inc.gcs_score,store)
        selected = result["selected"]
        if selected:
            inc.locked_hospital_id=selected["hospital_id"]
            inc.route_eta_min,inc.route_source,inc.route_polyline=selected["eta_min"],selected["source"],selected["polyline"]
            message=f"Readiness expired at {hospital.name}; rerouted to verified {selected['name']}"
            await ws_manager.broadcast("ER_PRE_ARRIVAL_ALARM",{"incident_id":inc.id,"case_code":inc.case_code,"hospital_id":inc.locked_hospital_id,"hospital_name":selected["name"],"eta_min":inc.route_eta_min,"trauma_type":inc.trauma_type,"auto_ivr_triggered":True})
        else:
            inc.locked_hospital_id=None
            inc.route_eta_min,inc.route_polyline=0,[]
            message=f"Readiness expired at {hospital.name}; no verified ER, explicit Auto-IVR required"
            await ws_manager.broadcast("AUTO_IVR_REQUIRED",{"incident_id":inc.id,"candidates":[r["hospital_id"] for r in result["rejected"]]})
        inc.routing_notes=list(inc.routing_notes or [])+[message]
        await transition_incident(db,inc,inc.state,actor="HOSPITAL_TRUTH_TTL",message=message,force=True)
    await db.commit()
