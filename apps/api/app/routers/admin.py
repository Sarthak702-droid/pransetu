from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.auth import get_actor_context
from app.db.models import AmbulanceUnit, Hospital, RakshakResponder
from app.db.session import get_db
from app.db.redis_client import redis_store
from app.services.hospital_truth import get_live_hospital_capability

router = APIRouter(prefix="/api/v1/admin", tags=["governance"])

class RosterUpdate(BaseModel):
    is_active: bool

class ApprovalUpdate(BaseModel):
    approved: bool
    reason: str = Field(min_length=3, max_length=300)

@router.get("/overview")
async def overview(actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    if actor["role"] == "MAINTAINER":
        from app.services.outbox import get_circuit_status
        return {"access":"ZERO_PII", "circuit":await get_circuit_status(), "service":"PranaSetu", "rosters":[], "hospitals":[], "units":[]}
    district = None if actor["role"] == "STATE_ADMIN" else actor["district"]
    hospitals = (await db.execute(select(Hospital))).scalars().all()
    responders = (await db.execute(select(RakshakResponder))).scalars().all()
    units = (await db.execute(select(AmbulanceUnit))).scalars().all()
    return {"access":actor["role"], "district":district or "Odisha", "hospitals":[await get_live_hospital_capability(h) for h in hospitals if district is None or h.district == district],
            "rosters":[{"id":r.id,"name":r.full_name,"district":r.district,"zone":r.zone,"is_active":r.is_active} for r in responders if district is None or r.district==district],
            "units":[{"id":u.id,"call_sign":u.call_sign,"status":u.status} for u in units if district is None or u.district==district]}

@router.post("/rakshaks/{volunteer_id}/shift")
async def update_shift(volunteer_id: str, payload: RosterUpdate, actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    r=await db.get(RakshakResponder,volunteer_id)
    if not r: raise HTTPException(404,"Responder not found")
    if actor["role"] not in {"STATE_ADMIN","DISTRICT_ADMIN","LOCAL_ADMIN"}: raise HTTPException(403,"Roster authority required")
    if actor["role"] != "STATE_ADMIN" and r.district != actor["district"]: raise HTTPException(403,"Outside district")
    r.is_active=payload.is_active
    await db.commit()
    return {"id":r.id,"is_active":r.is_active}

@router.post("/hospitals/{hospital_id}/approval")
async def approve(hospital_id: str, payload: ApprovalUpdate, actor: dict = Depends(get_actor_context), db: AsyncSession = Depends(get_db)):
    if actor["role"] != "STATE_ADMIN": raise HTTPException(403,"State hospital approval authority required")
    if not await db.get(Hospital,hospital_id): raise HTTPException(404,"Hospital not found")
    from app.db.models import GovernanceSetting
    key=f"hospital:approval:{hospital_id}"
    value={"approved":payload.approved,"reason":payload.reason,"actor":actor["actor"]}
    row=await db.get(GovernanceSetting,key)
    if row: row.value=value
    else: db.add(GovernanceSetting(key=key,value=value))
    await db.commit()
    await redis_store.set_json(key,value)
    if not payload.approved:
        from app.routers.hospitals import update_capabilities, HospitalCapabilityUpdate
        h=await db.get(Hospital,hospital_id)
        await update_capabilities(h.id,HospitalCapabilityUpdate(ct_scan_active=h.ct_scan_active,blood_bank_active=h.blood_bank_active,
            anesthetist_on_duty=h.anesthetist_on_duty,icu_beds_available=h.icu_beds_available,er_load_pct=h.er_load_pct),db=db)
    return value
