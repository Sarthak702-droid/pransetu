import math
from typing import Any
import httpx
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.auth import create_rakshak_token
from app.db.models import RakshakResponder
from app.db.redis_client import RedisStore, redis_store


def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


async def find_nearby_rakshaks(
    db: AsyncSession, lat: float, lng: float, radius_m: int = 2000, limit: int = 3
) -> list[dict[str, Any]]:
    """
    Use PostGIS ST_DWithin(geography, ..., radius_m) on PostgreSQL;
    fall back to Haversine scan in unit-test SQLite mode.
    """
    is_pg = db.bind is not None and db.bind.dialect.name == "postgresql"
    if is_pg:
        sql = text(
            """
            SELECT id, full_name, phone, district, zone, lat, lng, trained_tier,
                   ST_Distance(location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography) AS dist_m
            FROM rakshak_responders
            WHERE is_active = TRUE
              AND location IS NOT NULL
              AND ST_DWithin(location, ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography, :radius_m)
            ORDER BY dist_m ASC
            LIMIT :limit
            """
        )
        rows = (await db.execute(sql, {"lat": lat, "lng": lng, "radius_m": radius_m, "limit": limit})).mappings().all()
        return [dict(r) for r in rows]

    res = await db.execute(select(RakshakResponder).where(RakshakResponder.is_active.is_(True)))
    candidates = []
    for r in res.scalars().all():
        d = _haversine_m(lat, lng, r.lat, r.lng)
        if d <= radius_m:
            candidates.append(
                {
                    "id": r.id,
                    "full_name": r.full_name,
                    "phone": r.phone,
                    "district": r.district,
                    "zone": r.zone,
                    "lat": r.lat,
                    "lng": r.lng,
                    "trained_tier": r.trained_tier,
                    "dist_m": round(d, 1),
                }
            )
    candidates.sort(key=lambda x: x["dist_m"])
    return candidates[:limit]


async def dispatch_rakshaks(
    db: AsyncSession,
    incident_id: str,
    case_code: str,
    lat: float,
    lng: float,
    radius_m: int = 2000,
    store: RedisStore = redis_store,
) -> dict[str, Any]:
    """Ping 3 nearest active Rakshaks via WhatsApp/SMS with zero-login 30m token."""
    nearby = await find_nearby_rakshaks(db, lat, lng, radius_m=radius_m, limit=3)
    if not nearby and radius_m < 5000:
        nearby = await find_nearby_rakshaks(db, lat, lng, radius_m=5000, limit=3)
        radius_m = 5000

    settings = get_settings()
    dispatched: list[dict[str, Any]] = []
    for r in nearby:
        token = create_rakshak_token(r["id"], incident_id, ttl_minutes=30)
        channel = "WHATSAPP_SIMULATOR"
        if settings.whatsapp_access_token and settings.whatsapp_phone_number_id:
            try:
                async with httpx.AsyncClient(timeout=4.0) as client:
                    await client.post(
                        f"https://graph.facebook.com/v20.0/{settings.whatsapp_phone_number_id}/messages",
                        headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
                        json={
                            "messaging_product": "whatsapp",
                            "to": r["phone"].replace("+", ""),
                            "type": "text",
                            "text": {
                                "body": f"PRANASETU ALERT {case_code}: Crash {int(r['dist_m'])}m away. Tap to claim: /rakshak/{token}"
                            },
                        },
                    )
                channel = "WHATSAPP_CLOUD_API"
            except Exception:
                channel = "WHATSAPP_SIMULATOR_FALLBACK"

        dispatched.append(
            {
                "volunteer_id": r["id"],
                "full_name": r["full_name"],
                "phone": r["phone"],
                "distance_m": round(float(r["dist_m"]), 1),
                "channel": channel,
                "token": token,
                "magic_link": f"/rakshak/{token}",
                "fallback_ladder": "WhatsApp (0s) -> 2G SMS/IVR (30s) -> 5km Cascade (45s)",
            }
        )

    await store.set_json(
        f"rakshak:pings:{incident_id}",
        {"incident_id": incident_id, "radius_m": radius_m, "pings": dispatched},
        ex=1800,
    )
    return {"radius_m": radius_m, "pings": dispatched}


async def claim_rakshak_lock(
    incident_id: str, volunteer_id: str, store: RedisStore = redis_store
) -> tuple[bool, str | None]:
    """Atomic Redis SETNX lock so only the first Rakshak responder claims the incident."""
    settings = get_settings()
    key = f"lock:rakshak:incident:{incident_id}"
    acquired = await store.acquire_lock(key, volunteer_id, ex=settings.rakshak_lock_seconds)
    if acquired:
        return True, volunteer_id
    holder = await store.get(key)
    return False, holder
