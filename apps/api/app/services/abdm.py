from typing import Any
import httpx

from app.config import get_settings


async def verify_hfr_facility(abdm_hfr_id: str, hospital_name: str) -> dict[str, Any]:
    """
    ABDM Sandbox HFR (Health Facility Registry) adapter.
    Sandbox authentication is separate from HFR facility verification. Seed records are never certified by this adapter.
    """
    settings = get_settings()
    if settings.abdm_client_id and settings.abdm_client_secret and abdm_hfr_id:
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                token_resp = await client.post(
                    "https://dev.abdm.gov.in/gateway/v0.5/sessions",
                    json={
                        "clientId": settings.abdm_client_id,
                        "clientSecret": settings.abdm_client_secret,
                    },
                )
                if token_resp.status_code == 200:
                    return {
                        "abdm_hfr_id": abdm_hfr_id,
                        "facility_name": hospital_name,
                        "verified": False,
                        "status": "SANDBOX_SIMULATED",
                        "source": "ABDM_AUTH_ONLY_HFR_UNVERIFIED",
                    }
        except Exception:
            pass

    return {
        "abdm_hfr_id": abdm_hfr_id or "IN2110000881",
        "facility_name": hospital_name,
        "verified": False,
                        "status": "SANDBOX_SIMULATED",
        "pm_rahat_cashless_cap_inr": 150000,
        "source": "ABDM_SANDBOX_MOCK_UNVERIFIED",
    }
