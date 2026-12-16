from datetime import datetime, timedelta, timezone
import jwt
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.db.models import Incident, Hospital, AmbulanceUnit
from app.db.session import get_db

router = APIRouter(prefix="/api/v1/track", tags=["public_case_tracking"])

def tracking_response(result: dict) -> dict:
    now = datetime.now(timezone.utc)
    token = jwt.encode({"sub": result["incident_id"], "role":"TRACK", "exp": now+timedelta(hours=24)}, get_settings().secret_key, algorithm="HS256")
    hospital = result.get("hospital")
    return {"incident_id": result["incident_id"], "case_code": result["case_code"], "state":result["state"],
            "ambulance": result.get("ambulance"), "hospital": {"name":hospital["name"],"eta_min":hospital["eta_min"]} if hospital else None,
            "tracking_url": f"/track/{token}", "tracking_token":token}

@router.get("/{token}")
async def track(token: str, db: AsyncSession = Depends(get_db)):
    try:
        claims = jwt.decode(token, get_settings().secret_key, algorithms=["HS256"])
        if claims.get("role") != "TRACK": raise ValueError()
    except Exception: raise HTTPException(401, "Tracking link invalid or expired")
    inc = await db.get(Incident, claims["sub"])
    if not inc: raise HTTPException(404, "Case not found")
    hosp = await db.get(Hospital, inc.locked_hospital_id) if inc.locked_hospital_id else None
    unit = await db.get(AmbulanceUnit, inc.assigned_ambulance_id) if inc.assigned_ambulance_id else None
    return {"case_code":inc.case_code,"state":inc.state,"ambulance":unit.call_sign if unit else None,
            "hospital_name":hosp.name if hosp else None,"hospital_eta_min":inc.route_eta_min,
            "admitted":inc.pm_rahat_admitted,"created_at":inc.created_at.isoformat()}
