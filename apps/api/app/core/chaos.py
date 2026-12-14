from typing import Any
from app.db.redis_client import RedisStore, redis_store

CHAOS_KEY = "chaos:switches"
DEFAULT_CHAOS: dict[str, bool] = {
    "kill_4g": False,
    "kill_voice_ai": False,
    "close_bhadrak_icu": False,
    "kill_edar_server": False,
}


async def get_chaos_state(store: RedisStore = redis_store) -> dict[str, bool]:
    data = await store.get_json(CHAOS_KEY)
    if not data:
        return dict(DEFAULT_CHAOS)
    merged = dict(DEFAULT_CHAOS)
    for k in DEFAULT_CHAOS:
        if k in data:
            merged[k] = bool(data[k])
    return merged


async def set_chaos_switch(
    switch: str, enabled: bool, store: RedisStore = redis_store
) -> dict[str, Any]:
    if switch not in DEFAULT_CHAOS:
        raise ValueError(f"Unknown chaos switch: {switch}")
    state = await get_chaos_state(store)
    state[switch] = bool(enabled)
    await store.set_json(CHAOS_KEY, state)
    return state
