from datetime import datetime, timedelta, timezone
from typing import Any
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.core.chaos import get_chaos_state
from app.core.ws import ws_manager
from app.db.models import EdarRecord, OutboxEvent
from app.db.redis_client import RedisStore, redis_store
from app.services.govt_gateway import create_mock_govt

CIRCUIT_KEY = "circuit:edar_tms"

async def get_circuit_status(store: RedisStore = redis_store) -> dict[str, Any]:
    if (await get_chaos_state(store)).get("kill_edar_server"):
        return {"state": "OPEN", "reason": "CHAOS_KILL_EDAR_SERVER"}
    return await store.get_json(CIRCUIT_KEY) or {"state": "CLOSED", "reason": "HEALTHY"}

async def process_outbox_batch(db: AsyncSession, store: RedisStore = redis_store, *, force: bool = False) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    chaos = await get_chaos_state(store)
    prior = await store.get_json(CIRCUIT_KEY) or {}
    recovered = prior.get("state") == "OPEN" and not chaos.get("kill_edar_server")
    query = select(OutboxEvent).where(OutboxEvent.status.in_(["PENDING", "RETRYING", "DLQ"])).with_for_update(skip_locked=True)
    events = list((await db.execute(query)).scalars().all())
    synced = deferred = 0
    failed = False
    settings = get_settings()
    # Internal ASGI HTTP transport exercises the exact same validated sandbox routes
    # without requiring the server to call its own public network address.
    transport = None if settings.govt_mock_url else httpx.ASGITransport(app=create_mock_govt(store))
    base = settings.govt_mock_url or "http://mock-govt"
    async with httpx.AsyncClient(transport=transport, base_url=base, timeout=5) as client:
        for ev in events:
            due = ev.next_retry_at.replace(tzinfo=timezone.utc) if ev.next_retry_at and ev.next_retry_at.tzinfo is None else ev.next_retry_at
            if not (force or recovered):
                if ev.status == "DLQ" or (due and due > now): continue
            try:
                if chaos.get("kill_edar_server"): raise RuntimeError("503 NIC/NHA mock unavailable")
                targets = ["tms"] if ev.target == "TMS" else ["edar"]
                for target in targets:
                    response = await client.post(f"{base.rstrip('/')}/{target}", json=ev.payload,
                                                 headers={"Idempotency-Key": ev.id})
                    response.raise_for_status()
                    if response.json().get("accepted") is not True: raise RuntimeError("Missing government acknowledgment")
                ev.status, ev.last_error = "SANDBOX_SIMULATED", ""
                synced += 1
                if ev.target == "TMS":
                    edar = (await db.execute(select(EdarRecord).where(EdarRecord.incident_id == ev.aggregate_id))).scalar_one_or_none()
                    if edar and edar.verified_at: edar.tms_payout_status = "LOCKED_10_DAY"
            except Exception as exc:
                ev.retry_count += 1
                ev.last_error = str(exc)[:500]
                ev.next_retry_at = now + timedelta(minutes=[1, 5, 15][min(ev.retry_count - 1, 2)])
                ev.status = "DLQ" if ev.retry_count >= 5 else "RETRYING"
                deferred += 1
                failed = True
    state = "OPEN" if failed or chaos.get("kill_edar_server") else "CLOSED"
    await store.set_json(CIRCUIT_KEY, {"state": state, "reason": "GOVT_UNREACHABLE" if state == "OPEN" else "MOCK_ACKNOWLEDGED"})
    await db.commit()
    if synced: await ws_manager.broadcast("OUTBOX_SANDBOX_SIMULATED", {"synced_count": synced})
    return {"circuit": state, "synced": synced, "deferred": deferred, "adapter": "LOCAL_MOCK" if not settings.govt_mock_url else "CONFIGURED_MOCK"}
