import json
import time
from typing import Any
import httpx

from app.config import get_settings
from app.core.chaos import get_chaos_state
from app.db.redis_client import RedisStore, redis_store


async def analyze_voice_shadow(
    transcript_hint: str = "",
    language: str = "or-IN",
    audio_bytes: bytes | None = None,
    store: RedisStore = redis_store,
) -> dict[str, Any]:
    """
    Non-blocking Shadow Voice AI (Odia/Sambalpuri/Santali/Hindi).
    If chaos:kill_voice_ai is ON, returns in 0ms with bypassed=True so the call
    reaches the Human 108 Queue with zero delay.
    """
    t0 = time.perf_counter()
    chaos = await get_chaos_state(store)
    if chaos.get("kill_voice_ai"):
        return {
            "bypassed": True,
            "bypass_reason": "CHAOS_KILL_VOICE_AI_ACTIVE",
            "latency_ms": 0.0,
            "queue_target": "HUMAN_108_QUEUE",
            "transcript": transcript_hint or "[Voice AI Offline — Routed directly to Human 108 Dispatcher in 0ms]",
            "triage": {
                "is_genuine_emergency": True,
                "trauma_type": "HEAD",
                "victim_count": 1,
                "landmark": "Direct Human Verification Required",
            },
            "provider": "BYPASS_0MS",
        }

    settings = get_settings()
    transcript = transcript_hint.strip()

    # Real Groq Whisper / Bhashini transcription if audio_bytes & key provided
    if audio_bytes and settings.groq_api_key:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                    files={"file": ("crash.webm", audio_bytes, "audio/webm")},
                    data={"model": "whisper-large-v3"},
                )
                if resp.status_code == 200:
                    transcript = resp.json().get("text", transcript)
        except Exception:
            pass

    if not transcript:
        transcript = (
            "ଭଦ୍ରକ NH-16 ଚାରମ୍ପା ପାଖରେ ଟ୍ରକ୍ ଧକ୍କାରେ ଦୁଇଜଣ ଗୁରୁତର ଆହତ, ମୁଣ୍ଡରେ ଆଘାତ ଲାଗିଛି! "
            "(Bhadrak NH-16 Charampa truck collision, 2 critical victims, severe head injury!)"
        )

    if not transcript_hint and not (audio_bytes and settings.groq_api_key):
        transcript = "[Audio transcription unavailable: human dispatcher review required]"

    # Real Gemini Flash JSON extraction if key provided
    if settings.gemini_api_key:
        try:
            prompt = (
                "Extract emergency crash triage JSON from this Indian highway call transcript. "
                "Return ONLY JSON with keys: is_genuine_emergency (bool), "
                "trauma_type (HEAD|BLEEDING|POLYTRAUMA|GENERAL), victim_count (int), landmark (string). "
                f"Transcript ({language}): {transcript}"
            )
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={settings.gemini_api_key}",
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json"},
                    },
                )
                if resp.status_code == 200:
                    text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(text)
                    from pydantic import BaseModel, Field
                    from typing import Literal
                    class Triage(BaseModel):
                        is_genuine_emergency: bool
                        trauma_type: Literal["HEAD", "BLEEDING", "POLYTRAUMA", "GENERAL"]
                        victim_count: int = Field(ge=1, le=100)
                        landmark: str
                    parsed = Triage.model_validate(parsed).model_dump()
                    return {
                        "bypassed": False,
                        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                        "queue_target": "SHADOW_TAGGED_108_QUEUE",
                        "transcript": transcript,
                        "triage": parsed,
                        "provider": "GEMINI_2_5_FLASH",
                    }
        except Exception:
            pass

    # Deterministic keyword triage simulator fallback (zero-key safe & non-blocking)
    lower = transcript.lower()
    trauma = "HEAD" if any(k in lower for k in ["head", "ମୁଣ୍ଡ", "sar", "unconscious", "truck", "ଟ୍ରକ୍"]) else "POLYTRAUMA"
    if any(k in lower for k in ["bleed", "blood", "ରକ୍ତ", "khoon"]):
        trauma = "BLEEDING" if trauma != "HEAD" else "HEAD"
    victims = 2 if any(k in lower for k in ["2", "two", "ଦୁଇ", "do"]) else 1

    return {
        "bypassed": False,
        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        "queue_target": "SHADOW_TAGGED_108_QUEUE",
        "transcript": transcript,
        "triage": {
            "is_genuine_emergency": True,
            "trauma_type": trauma,
            "victim_count": victims,
            "landmark": "NH-16 Charampa Bypass, Bhadrak",
        },
        "provider": "SHADOW_AI_SIMULATOR",
    }
