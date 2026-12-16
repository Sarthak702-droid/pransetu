import hmac
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.core.auth import ROLES, get_actor_context, issue_session
from app.db.models import AmbulanceUnit, Hospital
from app.db.session import get_db

router = APIRouter(prefix="/api/v1/auth", tags=["access"])

class DemoSession(BaseModel):
    role: str
    pin: str
    district: str = "Bhadrak"
    facility_id: str = "HOSP-BHD-PVT1"
    unit_id: str = "AMB-BHD-01"
    device_id: str = Field(default="demo-tablet", min_length=1, max_length=64)

@router.post("/demo-session")
async def demo_session(payload: DemoSession, db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    if not settings.demo_mode:
        raise HTTPException(403, "Demo login disabled; configure your government identity provider")
    if not hmac.compare_digest(payload.pin, settings.demo_access_pin):
        raise HTTPException(401, "Incorrect demo access PIN")
    if payload.role not in ROLES or payload.role in {"BYSTANDER", "RAKSHAK"}:
        raise HTTPException(422, "Choose an operational role")
    scope = {"demo": True, "device_id": payload.device_id}
    district = payload.district
    if payload.role == "HOSPITAL_ER":
        facility = await db.get(Hospital, payload.facility_id)
        if not facility: raise HTTPException(404, "Hospital not found")
        district = facility.district
        scope["facility_id"] = facility.id
    if payload.role == "AMBULANCE_CREW":
        unit = await db.get(AmbulanceUnit, payload.unit_id)
        if not unit: raise HTTPException(404, "Ambulance not found")
        if not hmac.compare_digest(payload.pin, unit.device_pin):
            raise HTTPException(401, "Incorrect crew PIN")
        district = unit.district
        scope["unit_id"] = unit.id
    token = issue_session(payload.role, f"DEMO-{payload.role}", district, **scope)
    return {"access_token": token, "role": payload.role, "district": district, **scope}

@router.get("/me")
async def me(actor: dict = Depends(get_actor_context)):
    return actor
