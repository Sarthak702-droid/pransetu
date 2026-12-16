"""Documented PranaSetu mock contracts, not certified NIC/NHA schemas."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from app.core.chaos import get_chaos_state
from app.db.redis_client import redis_store

class EdarDraft(BaseModel):
    incident_id: str
    case_code: str
    district: str
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    hospital_id: str | None = None
    victim_count: int = Field(default=1, ge=1)

class TmsClaim(EdarDraft):
    verified_by: str
    pm_rahat_amount_inr: int = Field(default=150000, ge=0)

def create_mock_govt(store=redis_store):
    mock = FastAPI(title="PranaSetu local government sandbox (mock)")

    async def check_available():
        if (await get_chaos_state(store))["kill_edar_server"]:
            raise HTTPException(503, "Government mock unavailable")

    @mock.post("/edar")
    async def edar(payload: EdarDraft):
        await check_available()
        return {"accepted": True, "nic_ack_id": f"MOCK-NIC-{payload.incident_id}"}

    @mock.post("/tms")
    async def tms(payload: TmsClaim):
        await check_available()
        return {"accepted": True, "tms_claim_ref": f"MOCK-TMS-{payload.incident_id}", "payout_window_days": 10}

    return mock
