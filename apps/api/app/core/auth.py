from datetime import datetime, timedelta, timezone
from typing import Any
import jwt
from fastapi import Header, HTTPException, status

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


async def get_actor_context(
    x_prana_role: str | None = Header(default="DISPATCHER"),
    x_prana_actor: str | None = Header(default="OD-CMD-01"),
) -> dict[str, str]:
    role = (x_prana_role or "DISPATCHER").upper()
    if role not in ROLES:
        role = "DISPATCHER"
    return {
        "role": role,
        "actor": x_prana_actor or "OD-CMD-01",
        "tier": ROLES[role]["tier"],
        "authority": ROLES[role]["authority"],
    }
