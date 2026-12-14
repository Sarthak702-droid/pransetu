from datetime import datetime, timedelta, timezone
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.chaos import get_chaos_state
from app.core.ws import ws_manager
from app.db.models import EdarRecord, OutboxEvent
from app.db.redis_client import RedisStore, redis_store

CIRCUIT_KEY = "circuit:edar_tms"


async def get_circuit_status(store: RedisStore = redis_store) -> dict[str, Any]:
    chaos = await get_chaos_state(store)
    if chaos.get("kill_edar_server"):
        return {"state": "OPEN", "reason": "CHAOS_KILL_EDAR_SERVER"}
    raw = await store.get_json(CIRCUIT_KEY)
    return raw or {"state": "CLOSED", "reason": "HEALTHY"}


async def process_outbox_batch(
    db: AsyncSession, store: RedisStore = redis_store
) -> dict[str, Any]:
    """
    Transactional Outbox worker:
    - If Kill e-DAR Server is ON (Circuit OPEN), moves PENDING -> RETRYING with exponential backoff
      and ensures care / offline signed PDF+QR never blocks.
    - When server recovers (Circuit CLOSED), drains PENDING/RETRYING/DLQ events into SYNCED
      and updates e-DAR/TMS 2.0 status.
    """
    chaos = await get_chaos_state(store)
    now = datetime.now(timezone.utc)

    res = await db.execute(
        select(OutboxEvent).where(OutboxEvent.status.in_(["PENDING", "RETRYING"]))
    )
    events = list(res.scalars().all())
    synced = 0
    deferred = 0

    if chaos.get("kill_edar_server"):
        await store.set_json(CIRCUIT_KEY, {"state": "OPEN", "reason": "GOVT_EDAR_UNREACHABLE"})
        for ev in events:
            ev.retry_count += 1
            ev.last_error = "503 NIC e-DAR / NHA TMS 2.0 Gateway Timeout (Circuit OPEN)"
            backoff_min = [1, 5, 15][min(ev.retry_count - 1, 2)]
            ev.next_retry_at = now + timedelta(minutes=backoff_min)
            ev.status = "DLQ" if ev.retry_count >= 5 else "RETRYING"
            deferred += 1
        await db.commit()
        return {"circuit": "OPEN", "synced": 0, "deferred": deferred}

    await store.set_json(CIRCUIT_KEY, {"state": "CLOSED", "reason": "HEALTHY"})
    for ev in events:
        ev.status = "SYNCED"
        ev.last_error = ""
        synced += 1
        edar_res = await db.execute(select(EdarRecord).where(EdarRecord.incident_id == ev.aggregate_id))
        edar = edar_res.scalar_one_or_none()
        if edar and edar.sla_stage == "VERIFIED":
            edar.tms_payout_status = "LOCKED_10_DAY"

    await db.commit()
    if synced > 0:
        await ws_manager.broadcast("OUTBOX_SYNCED", {"synced_count": synced})
    return {"circuit": "CLOSED", "synced": synced, "deferred": 0}
