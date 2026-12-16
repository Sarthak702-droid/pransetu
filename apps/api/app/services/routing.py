import math
from typing import Any
import httpx

from app.config import get_settings
from app.core.chaos import get_chaos_state
from app.db.redis_client import RedisStore, redis_store


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


async def get_mappls_token(store: RedisStore = redis_store) -> str | None:
    settings = get_settings()
    if not (settings.mappls_client_id and settings.mappls_client_secret):
        return None
    cached = await store.get("mappls:oauth_token")
    if cached:
        return cached
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                "https://outpost.mapmyindia.com/api/security/oauth/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": settings.mappls_client_id,
                    "client_secret": settings.mappls_client_secret,
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                token = data.get("access_token")
                expires = max(60, int(data.get("expires_in", 3600)) - 60)
                if token:
                    await store.set("mappls:oauth_token", token, ex=expires)
                    return token
    except Exception:
        return None
    return None


async def compute_route_eta(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    store: RedisStore = redis_store,
) -> dict[str, Any]:
    """
    Primary: Mappls Route ETA API (with Redis-cached OAuth2 token).
    Fallback 1: OSRM public NH/SH driving route.
    Fallback 2: Offline Haversine NH-16 speed estimate + cached straight polyline (when kill_4g is ON).
    """
    chaos = await get_chaos_state(store)
    dist_km = haversine_km(origin_lat, origin_lng, dest_lat, dest_lng)
    fallback_polyline = [[origin_lng, origin_lat], [dest_lng, dest_lat]]

    cache_key = f"route:{origin_lat:.5f}:{origin_lng:.5f}:{dest_lat:.5f}:{dest_lng:.5f}"
    cached = await store.get_json(cache_key)
    async def remember(result):
        await store.set_json(cache_key, result, ex=86400)
        return result
    if chaos.get("kill_4g"):
        if cached: return {**cached, "source": "OFFLINE_CACHE"}
        eta_min = max(2.0, round((dist_km / 45.0) * 60.0, 1))
        return {
            "eta_min": eta_min,
            "distance_km": round(dist_km, 2),
            "source": "OFFLINE_ESTIMATE",
            "polyline": fallback_polyline,
        }

    # 1. Try Mappls Primary
    settings = get_settings()
    token = settings.mappls_static_key or await get_mappls_token(store)
    if token:
        try:
            url = (f"https://route.mappls.com/route/direction/route_eta/driving/{origin_lng},{origin_lat};{dest_lng},{dest_lat}"
                   if settings.mappls_static_key else f"https://apis.mappls.com/advancedmaps/v1/{token}/route_eta/driving/{origin_lng},{origin_lat};{dest_lng},{dest_lat}")
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(url, params={"geometries": "geojson", "overview": "full", **({"access_token": token} if settings.mappls_static_key else {})})
                if resp.status_code == 200:
                    data = resp.json()
                    route = (data.get("routes") or data.get("results", {}).get("trips") or data.get("results", {}).get("routes"))[0]
                    return await remember({
                        "eta_min": max(1.0, round(route["duration"] / 60.0, 1)),
                        "distance_km": round(route["distance"] / 1000.0, 2),
                        "source": "MAPPLS",
                        "polyline": route.get("geometry", {}).get("coordinates", fallback_polyline),
                    })
        except Exception:
            pass

    # 2. Try OSRM Fallback
    try:
        osrm_url = (
            f"https://router.project-osrm.org/route/v1/driving/"
            f"{origin_lng},{origin_lat};{dest_lng},{dest_lat}"
        )
        async with httpx.AsyncClient(timeout=2.5) as client:
            resp = await client.get(osrm_url, params={"overview": "full", "geometries": "geojson"})
            if resp.status_code == 200:
                payload = resp.json()
                if payload.get("routes"):
                    route = payload["routes"][0]
                    return await remember({
                        "eta_min": max(1.0, round(route["duration"] / 60.0, 1)),
                        "distance_km": round(route["distance"] / 1000.0, 2),
                        "source": "OSRM",
                        "polyline": route.get("geometry", {}).get("coordinates", fallback_polyline),
                    })
    except Exception:
        pass

    if cached: return {**cached, "source": "CACHED_ROUTE"}

    # 3. Deterministic estimate (not turn-by-turn navigation)
    eta_min = max(2.0, round((dist_km / 48.0) * 60.0, 1))
    return {
        "eta_min": eta_min,
        "distance_km": round(dist_km, 2),
        "source": "HAVERSINE_NH_FALLBACK",
        "polyline": fallback_polyline,
    }
