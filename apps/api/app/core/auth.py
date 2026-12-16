from datetime import datetime, timedelta, timezone
from typing import Any
import jwt
from fastapi import HTTPException, Request, status

from app.config import get_settings

ROLES = {
    "BYSTANDER": {"tier": "ZERO_LOGIN", "authority": "REPORT_CRASH"},
    "RAKSHAK": {"tier": "ZERO_LOGIN_TOKEN", "authority": "FIRST_AID_CLAIM"},
    "AMBULANCE_CREW": {"tier": "DEVICE_PIN", "authority": "CLINICAL_OVERRIDE"},
    "DISPATCHER": {"tier": "SSO_2FA", "authority": "FINAL_DISPATCH"},
    "HOSPITAL_ER": {"tier": "ROLE_2FA", "authority": "PM_RAHAT_ADMIT"},
    "POLICE": {"tier": "GOVT_SSO", "authority": "EDAR_1CLICK_VERIFY"},
    "COLLECTOR": {"tier": "TIER2_ADMIN", "authority": "DISTRICT_SCORECARD"},
    "STATE_ADMIN": {"tier": "TIER1_SUPER", "authority": "STATE_GOVERNANCE"},
    "DISTRICT_ADMIN": {"tier": "TIER2_ADMIN", "authority": "DISTRICT_ROSTERS"},
    "LOCAL_ADMIN": {"tier": "TIER3_ADMIN", "authority": "NODE_ROSTERS"},
    "MAINTAINER": {"tier": "ZERO_PII", "authority": "INFRA_ONLY"},
}


def create_rakshak_token(volunteer_id: str, incident_id: str, ttl_minutes: int = 30) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": volunteer_id,
        "incident_id": incident_id,
        "role": "RAKSHAK",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def verify_rakshak_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        data = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        if data.get("role") != "RAKSHAK":
            raise ValueError("Invalid role")
        return data
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired Rakshak 30m token: {exc}",
        ) from exc


def create_role_token(role: str, actor_id: str, district: str = "Bhadrak") -> str:
    if role not in ROLES:
        raise ValueError(f"Unknown role: {role}")
    settings = get_settings()
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": actor_id,
            "role": role,
            "district": district,
            "tier": ROLES[role]["tier"],
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=12)).timestamp()),
        },
        settings.secret_key,
        algorithm="HS256",
    )


async def get_actor_context(request: Request) -> dict:
    actor = getattr(request.state, "actor", None)
    if not actor:
        raise HTTPException(status_code=401, detail="Sign in to an operational role first")
    return actor


def decode_role_token(token: str) -> dict:
    try:
        data = jwt.decode(token, get_settings().secret_key, algorithms=["HS256"])
        if data.get("role") not in ROLES or data.get("role") == "RAKSHAK":
            raise ValueError("Wrong token type")
        return {**data, "actor": data["sub"]}
    except Exception:
        raise HTTPException(status_code=401, detail="Session expired; sign in again")


def check_incident_scope(actor: dict, incident) -> None:
    role = actor["role"]
    if role == "HOSPITAL_ER" and incident.locked_hospital_id != actor.get("facility_id"):
        raise HTTPException(403, "This case belongs to another ER")
    if role == "AMBULANCE_CREW" and incident.assigned_ambulance_id != actor.get("unit_id"):
        raise HTTPException(403, "This case is not assigned to your unit")
    if role in {"POLICE", "DISPATCHER"} and incident.district != actor.get("district"):
        raise HTTPException(403, "Case outside your jurisdiction")


def issue_session(role: str, actor_id: str, district: str, **scope) -> str:
    token = create_role_token(role, actor_id, district)
    claims = jwt.decode(token, get_settings().secret_key, algorithms=["HS256"])
    return jwt.encode({**claims, **scope}, get_settings().secret_key, algorithm="HS256")
