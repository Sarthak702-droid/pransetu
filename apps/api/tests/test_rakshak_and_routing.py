import asyncio

from app.core.chaos import set_chaos_switch
from app.services.hospital_truth import compute_trauma_score, select_best_hospital
from app.services.rakshak import claim_rakshak_lock, find_nearby_rakshaks


async def test_rakshak_2km_search_and_atomic_setnx_lock(seeded_env):
    db, store = seeded_env
    nearby = await find_nearby_rakshaks(db, lat=21.0574, lng=86.4963, radius_m=2000, limit=3)
    assert len(nearby) == 3
    assert all(r["dist_m"] <= 2000 for r in nearby)

    # Simulate 3 volunteers clicking Accept simultaneously -> only 1 wins Redis SETNX lock
    results = await asyncio.gather(
        claim_rakshak_lock("INC-RACE-1", nearby[0]["id"], store=store),
        claim_rakshak_lock("INC-RACE-1", nearby[1]["id"], store=store),
        claim_rakshak_lock("INC-RACE-1", nearby[2]["id"], store=store),
    )
    winners = [r for r in results if r[0] is True]
    losers = [r for r in results if r[0] is False]
    assert len(winners) == 1
    assert len(losers) == 2


async def test_trauma_router_skips_closed_bhadrak_icu_and_triggers_auto_ivr(seeded_env):
    db, store = seeded_env

    # Close DHH Bhadrak ICU via Chaos switch
    await set_chaos_switch("close_bhadrak_icu", True, store=store)
    # Force offline straight-line ETA so test never depends on external internet
    await set_chaos_switch("kill_4g", True, store=store)

    res = await select_best_hospital(
        db, crash_lat=21.0574, crash_lng=86.4963, trauma_type="HEAD", gcs_score=6, store=store
    )
    rejected_ids = [r["hospital_id"] for r in res["rejected"]]
    assert "HOSP-BHD-DHH" in rejected_ids
    assert res["auto_ivr_triggered"] is True
    assert res["selected"]["hospital_id"] != "HOSP-BHD-DHH"
    assert res["selected"]["tier"] == "PRIVATE_EMPANELLED"


async def test_6h_ttl_expiry_rejects_hospital(seeded_env):
    db, store = seeded_env
    await set_chaos_switch("kill_4g", True, store=store)
    await store.delete("hosp:status:HOSP-BHD-DHH")

    res = await select_best_hospital(
        db, crash_lat=21.0574, crash_lng=86.4963, trauma_type="HEAD", gcs_score=7, store=store
    )
    bhadrak_rej = next(r for r in res["rejected"] if r["hospital_id"] == "HOSP-BHD-DHH")
    assert "6H_TTL_EXPIRED" in bhadrak_rej["rejected_reasons"]


def test_deterministic_scoring_formula_bounds():
    fast_ready = compute_trauma_score(eta_min=6.0, capability_match=1.0, pm_rahat_empanelled=True, er_load_pct=20)
    slow_busy = compute_trauma_score(eta_min=30.0, capability_match=0.5, pm_rahat_empanelled=False, er_load_pct=90)
    assert fast_ready > slow_busy
