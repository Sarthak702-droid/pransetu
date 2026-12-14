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
    ttl_valid = cached is not None and ttl_sec > 0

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

    for h in candidates:
        cap = await get_live_hospital_capability(h, store)
        route = await compute_route_eta(crash_lat, crash_lng, h.lat, h.lng, store)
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

    # If all top candidates failed strict gate, fall back via Auto-IVR to highest-tier nearby hospital
    if not scored and candidates:
        auto_ivr_triggered = True
        fallback_h = candidates[0]
        cap = await get_live_hospital_capability(fallback_h, store)
        route = await compute_route_eta(crash_lat, crash_lng, fallback_h.lat, fallback_h.lng, store)
        scored.append({**cap, **route, "capability_match": 0.5, "score": 0.25, "auto_ivr_fallback": True})

    scored.sort(key=lambda x: x["score"], reverse=True)
    selected = scored[0]

    return {
        "selected": selected,
        "ranked_candidates": scored,
        "rejected": rejected,
        "auto_ivr_triggered": auto_ivr_triggered,
    }
