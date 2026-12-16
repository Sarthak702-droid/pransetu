from fastapi import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from app.core.auth import decode_role_token

# Signed sessions, with permissions enforced server-side; public intake remains zero-login.
class AccessMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        path = request.url.path
        public = ("/api/v1/intake/", "/api/v1/iot/", "/api/v1/rakshak/token/", "/api/v1/track/", "/api/v1/hospital-shift/")
        if request.method == "OPTIONS" or path in {"/health", "/docs", "/openapi.json", "/api/v1/auth/demo-session", "/api/v1/epics", "/api/v1/health/modules"} or path.startswith(public) or path in {"/api/v1/rakshak/claim", "/api/v1/rakshak/arrived", "/api/v1/rakshak/decline", "/api/v1/rakshak/handover"}:
            return await call_next(request)
        if path.startswith("/api/mock-govt/"):
            return await call_next(request)
        if not path.startswith("/api/"):
            return await call_next(request)
        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        try:
            actor = decode_role_token(token)
            role = actor["role"]
            allowed = {"STATE_ADMIN"}
            if path.startswith("/api/v1/auth/"): allowed.update({role})
            elif "/admin/" in path: allowed.update({"DISTRICT_ADMIN", "LOCAL_ADMIN", "MAINTAINER"} if request.method == "GET" else {"DISTRICT_ADMIN", "LOCAL_ADMIN"})
            elif "scorecard" in path: allowed.update({"DISPATCHER", "COLLECTOR"})
            elif "/police/" in path: allowed.update({"POLICE"})
            elif "/chaos" in path or "/outbox" in path: allowed.update({"DISPATCHER"})
            elif "/rakshak/responders" in path: allowed.update({"DISPATCHER"})
            elif "/rah-veer/" in path: allowed.update({"HOSPITAL_ER", "DISPATCHER"})
            elif "/hospitals" in path:
                allowed.update({"DISPATCHER", "AMBULANCE_CREW", "HOSPITAL_ER"} if request.method == "GET" else {"HOSPITAL_ER"})
                if role == "HOSPITAL_ER" and request.method != "GET" and path.split("/")[4] != actor.get("facility_id"):
                    raise HTTPException(403, "Update only your own hospital")
            elif path.endswith("/handover") or path.endswith("/admit") or path.endswith("/rah-veer"):
                allowed.update({"HOSPITAL_ER"})
            elif path.endswith("/vitals") or path.endswith("/reroute") or path.endswith("/road-blocked"):
                allowed.update({"AMBULANCE_CREW", "DISPATCHER"})
            elif "/ambulances" in path and request.method != "GET": allowed.update({"DISPATCHER", "AMBULANCE_CREW"})
            elif "/incidents" in path or "/ambulances" in path:
                allowed.update({"DISPATCHER", "AMBULANCE_CREW", "HOSPITAL_ER"})
            if role not in allowed: raise HTTPException(403, "This role cannot access this resource")
            request.state.actor = actor
        except HTTPException as exc:
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
        return await call_next(request)
