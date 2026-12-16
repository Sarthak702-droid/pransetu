from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import verify_rakshak_token
from app.core.fsm import transition_incident
from app.core.ws import ws_manager
from app.db.models import Incident, RakshakResponder
from app.db.session import get_db
from app.services.rakshak import claim_rakshak_lock

router = APIRouter(prefix="/api/v1/rakshak", tags=["rakshak"])


class RakshakTokenAction(BaseModel):
    token: str


@router.get("/responders")
async def list_responders(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(RakshakResponder))).scalars().all()
    return {
        "responders": [
            {
                "id": r.id,
                "full_name": r.full_name,
                "phone": r.phone,
                "district": r.district,
                "zone": r.zone,
                "lat": r.lat,
                "lng": r.lng,
                "is_active": r.is_active,
                "trained_tier": r.trained_tier,
            }
            for r in rows
        ]
    }


@router.get("/token/{token}")
async def get_rakshak_assignment(token: str, db: AsyncSession = Depends(get_db)):
    claims = verify_rakshak_token(token)
    inc = await db.get(Incident, claims["incident_id"])
    vol = await db.get(RakshakResponder, claims["sub"])
    if not inc or not vol:
        raise HTTPException(status_code=404, detail="Assignment not found")

    if inc.pm_rahat_admitted:
        raise HTTPException(410, "Assignment closed after ER admission")
    return {
        "volunteer": {"id": vol.id, "full_name": vol.full_name, "zone": vol.zone},
        "incident": {
            "id": inc.id,
            "case_code": inc.case_code,
            "district": inc.district,
            "lat": inc.lat,
            "lng": inc.lng,
            "trauma_type": inc.trauma_type,
            "victim_count": inc.victim_count,
            "already_claimed_by": inc.assigned_rakshak_id,
        },
        "first_aid_steps": [
            "1. Ensure highway scene safety: place reflector/hazard warning 30m upstream of crash.",
            "2. Check airway & breathing; DO NOT twist neck if HEAD/spinal trauma suspected.",
            "3. Apply firm clean cloth pressure on active bleeding until 108 arrives.",
        ],
    }


@router.post("/claim")
async def claim_incident(payload: RakshakTokenAction, db: AsyncSession = Depends(get_db)):
    claims = verify_rakshak_token(payload.token)
    incident_id = claims["incident_id"]
    volunteer_id = claims["sub"]

    inc = await db.get(Incident, incident_id, with_for_update=True)
    if not inc or inc.pm_rahat_admitted: raise HTTPException(410, "Assignment closed")
    if inc.assigned_rakshak_id: raise HTTPException(409, "Already assigned")
    won, holder = await claim_rakshak_lock(incident_id, volunteer_id)
    if not won:
        raise HTTPException(
            status_code=409,
            detail=f"Incident already claimed atomically via Redis SETNX by {holder}",
        )

    inc = await db.get(Incident, incident_id)
    vol = await db.get(RakshakResponder, volunteer_id)
    if not inc or not vol:
        raise HTTPException(status_code=404, detail="Incident or Rakshak not found")

    inc.assigned_rakshak_id = vol.id
    await transition_incident(
        db,
        inc,
        inc.state,
        actor=f"RAKSHAK:{vol.full_name}",
        message=f"Rakshak {vol.full_name} won atomic Redis SETNX claim lock and is proceeding to scene",
        meta={"volunteer_id": vol.id},
        force=True,
    )
    await db.commit()
    await ws_manager.broadcast(
        "RAKSHAK_CLAIMED",
        {"incident_id": inc.id, "volunteer_id": vol.id, "full_name": vol.full_name},
    )
    return {"claimed": True, "incident_id": inc.id, "volunteer_id": vol.id, "full_name": vol.full_name}


@router.post("/arrived")
async def rakshak_arrived(payload: RakshakTokenAction, db: AsyncSession = Depends(get_db)):
    claims = verify_rakshak_token(payload.token)
    inc = await db.get(Incident, claims["incident_id"])
    vol = await db.get(RakshakResponder, claims["sub"])
    if not inc or not vol:
        raise HTTPException(status_code=404, detail="Not found")

    if inc.pm_rahat_admitted: raise HTTPException(410, "Assignment closed")
    if inc.assigned_rakshak_id != vol.id: raise HTTPException(403, "Accept this assignment first")
    await transition_incident(
        db,
        inc,
        inc.state,
        actor=f"RAKSHAK:{vol.full_name}",
        message=f"Rakshak {vol.full_name} reached crash site & started Golden-Hour stabilization",
        force=True,
    )
    await db.commit()
    await ws_manager.broadcast(
        "RAKSHAK_ARRIVED",
        {"incident_id": inc.id, "volunteer_id": vol.id, "full_name": vol.full_name},
    )
    return {"arrived": True, "incident_id": inc.id}


@router.post("/decline")
async def decline(payload: RakshakTokenAction, db: AsyncSession = Depends(get_db)):
    claims = verify_rakshak_token(payload.token)
    inc = await db.get(Incident, claims["incident_id"])
    if not inc or inc.pm_rahat_admitted: raise HTTPException(410, "Assignment closed")
    if inc.assigned_rakshak_id == claims["sub"]: raise HTTPException(409, "Contact dispatcher to release an accepted assignment")
    from app.db.redis_client import redis_store
    state = await redis_store.get_json(f"rakshak:pings:{inc.id}")
    if state:
        state["pings"] = [p for p in state["pings"] if p["volunteer_id"] != claims["sub"]]
        await redis_store.set_json(f"rakshak:pings:{inc.id}", state, ex=1800)
    return {"declined": True}


@router.post("/handover")
async def handover(payload: RakshakTokenAction, db: AsyncSession = Depends(get_db)):
    from datetime import datetime, timedelta, timezone
    import jwt
    from app.config import get_settings
    from app.core.crypto import build_qr_png_base64
    claims = verify_rakshak_token(payload.token)
    inc = await db.get(Incident, claims["incident_id"])
    if not inc or inc.pm_rahat_admitted: raise HTTPException(410, "Assignment closed")
    if inc.assigned_rakshak_id != claims["sub"]: raise HTTPException(403, "Only assigned responder can hand over")
    token = jwt.encode({"sub":claims["sub"],"incident_id":inc.id,"role":"HANDOVER","exp":datetime.now(timezone.utc)+timedelta(minutes=30)},get_settings().secret_key,algorithm="HS256")
    text = f"PRANASETU-HANDOVER|{token}"
    return {"qr_png_base64":build_qr_png_base64(text),"handover_text":text}
