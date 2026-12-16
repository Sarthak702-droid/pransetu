from datetime import datetime, timedelta, timezone
import jwt
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.core.auth import get_actor_context
from app.db.models import Hospital
from app.db.session import get_db
from app.routers.hospitals import HospitalCapabilityUpdate, update_capabilities
from app.services.hospital_truth import get_live_hospital_capability

router=APIRouter(tags=["zero_login_shift"])

@router.post("/api/v1/hospitals/{hospital_id}/shift-link")
async def issue_shift_link(hospital_id:str,actor:dict=Depends(get_actor_context),db:AsyncSession=Depends(get_db)):
    if actor["role"] not in {"STATE_ADMIN","HOSPITAL_ER"}: raise HTTPException(403,"ER authority required")
    hospital=await db.get(Hospital,hospital_id)
    if not hospital: raise HTTPException(404,"Hospital not found")
    token=jwt.encode({"sub":hospital_id,"role":"ER_SHIFT","exp":datetime.now(timezone.utc)+timedelta(hours=6)},get_settings().secret_key,algorithm="HS256")
    return {"shift_url":f"/shift/{token}","expires_in_seconds":21600}

async def shift_hospital(token,db):
    try:
        claims=jwt.decode(token,get_settings().secret_key,algorithms=["HS256"])
        if claims.get("role")!="ER_SHIFT": raise ValueError()
    except Exception: raise HTTPException(401,"Shift link invalid or expired")
    hospital=await db.get(Hospital,claims["sub"])
    if not hospital: raise HTTPException(404,"Hospital not found")
    return hospital

@router.get("/api/v1/hospital-shift/{token}")
async def read_shift(token:str,db:AsyncSession=Depends(get_db)):
    hospital=await shift_hospital(token,db)
    return await get_live_hospital_capability(hospital)

@router.post("/api/v1/hospital-shift/{token}")
async def quick_reply(token:str,payload:HospitalCapabilityUpdate,db:AsyncSession=Depends(get_db)):
    hospital=await shift_hospital(token,db)
    return await update_capabilities(hospital.id,payload,db)
