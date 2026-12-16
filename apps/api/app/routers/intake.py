from typing import Literal
from fastapi import BackgroundTasks, APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ws import ws_manager
from app.db.session import get_db
from app.services.intake import parse_sms_packet
from app.services.orchestrator import orchestrate_new_crash
from app.services.voice_ai import analyze_voice_shadow
from app.routers.tracking import tracking_response

router = APIRouter(prefix="/api/v1", tags=["intake"])


class SensorIntakeRequest(BaseModel):
    request_id: str | None = Field(default=None, max_length=64)
    source: Literal["PHONE_MEMS", "CCTV_IEMS", "I3MS_TRUCK", "LORA_SOS"] = Field(default="PHONE_MEMS")  # PHONE_MEMS | CCTV_IEMS | I3MS_TRUCK | LORA_SOS
    device_id: str = Field(default="OD-NH16-MEMS-01")
    lat: float = Field(default=21.0574, ge=-90, le=90)
    lng: float = Field(default=86.4963, ge=-180, le=180)
    mappls_eloc: str = Field(default="BHD108")
    g_force: float = Field(default=5.4, ge=0)
    confidence: float = Field(default=0.94, ge=0, le=1)
    trauma_type: Literal["HEAD", "BLEEDING", "POLYTRAUMA", "GENERAL"] = Field(default="HEAD")
    gcs_score: int = Field(default=7, ge=3, le=15)
    victim_count: int = Field(default=1, ge=1, le=100)
    timestamp_utc: str | None = None


class SmsIntakeRequest(BaseModel):
    body: str = Field(default="PS1|21.0574,86.4963|HEAD|2|A7F2")
    sender: str = Field(default="+919437009999")


class WebSosRequest(BaseModel):
    lat: float = Field(default=21.0574, ge=-90, le=90)
    lng: float = Field(default=86.4963, ge=-180, le=180)
    trauma_type: Literal["HEAD", "BLEEDING", "POLYTRAUMA", "GENERAL"] = Field(default="HEAD")
    victim_count: int = Field(default=1, ge=1, le=100)
    note: str = Field(default="Zero-login Bystander Web SOS")


@router.post("/intake/sensor")
async def intake_sensor(payload: SensorIntakeRequest, db: AsyncSession = Depends(get_db)):
    if payload.source == "PHONE_MEMS" and payload.g_force <= 4:
        raise HTTPException(422, "Phone MEMS intake requires impact above 4G")
    if payload.request_id:
        from sqlalchemy import select
        from app.db.models import Incident, Hospital, AmbulanceUnit
        previous = (await db.execute(select(Incident).where(Incident.device_id == f"evt:{payload.request_id}"))).scalars().first()
        if previous:
            hosp = await db.get(Hospital, previous.locked_hospital_id) if previous.locked_hospital_id else None
            unit = await db.get(AmbulanceUnit, previous.assigned_ambulance_id) if previous.assigned_ambulance_id else None
            return tracking_response({"incident_id":previous.id,"case_code":previous.case_code,"state":previous.state,
                "ambulance":unit.call_sign if unit else None,"hospital":{"name":hosp.name,"eta_min":previous.route_eta_min} if hosp else None})
    return tracking_response(await orchestrate_new_crash(
        db,
        source=payload.source,
        lat=payload.lat,
        lng=payload.lng,
        device_id=f"evt:{payload.request_id}" if payload.request_id else payload.device_id,
        mappls_eloc=payload.mappls_eloc,
        g_force=payload.g_force,
        confidence=payload.confidence,
        trauma_type=payload.trauma_type,
        gcs_score=payload.gcs_score,
        victim_count=payload.victim_count,
        actor=f"SENSOR:{payload.source}",
    ))


@router.post("/intake/sms-webhook")
async def intake_sms(payload: SmsIntakeRequest, db: AsyncSession = Depends(get_db)):
    try:
        parsed = parse_sms_packet(payload.body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    result = await orchestrate_new_crash(
        db,
        source="SMS_2G",
        device_id=payload.sender,
        lat=parsed.lat,
        lng=parsed.lng,
        trauma_type=parsed.trauma_type,
        victim_count=parsed.victim_count,
        gcs_score=6 if parsed.trauma_type == "HEAD" else 11,
        actor=f"SMS_2G:{payload.sender}",
    )
    result = tracking_response(result)
    result["sms_parsed"] = {
        "version": parsed.version,
        "checksum": parsed.checksum,
        "checksum_valid": parsed.checksum_valid,
    }
    return result


async def _shadow_voice_update(incident_id: str, transcript: str, language: str, audio_bytes: bytes | None):
    from app.db.session import AsyncSessionLocal
    from app.db.models import Incident
    result = await analyze_voice_shadow(transcript_hint=transcript, language=language, audio_bytes=audio_bytes)
    async with AsyncSessionLocal() as db:
        inc = await db.get(Incident, incident_id)
        if inc:
            inc.voice_transcript = result["transcript"]
            inc.voice_ai_bypassed = result["bypassed"]
            # Shadow annotations never silently overwrite a crew's clinical assessment.
            from app.core.fsm import transition_incident
            await transition_incident(db, inc, inc.state, actor="SHADOW_VOICE_AI",
                                      message=f"Shadow triage ({result['provider']}): {result['triage']}", force=True)
            await db.commit()
    await ws_manager.broadcast("VOICE_AI_TRIAGE", {"incident_id": incident_id})


@router.post("/intake/voice")
async def intake_voice(
    background: BackgroundTasks,
    transcript_hint: str = Form(default=""), language: str = Form(default="or-IN"),
    lat: float = Form(default=21.0574, ge=-90, le=90), lng: float = Form(default=86.4963, ge=-180, le=180),
    audio: UploadFile | None = File(default=None), db: AsyncSession = Depends(get_db),
):
    audio_bytes = await audio.read(10 * 1024 * 1024 + 1) if audio else None
    if audio_bytes and len(audio_bytes) > 10 * 1024 * 1024:
        raise HTTPException(413, "Audio limit is 10MB")
    # Persist human intake and reserve 108 before any external speech/LLM request.
    incident = await orchestrate_new_crash(db, source="VOICE_108", lat=lat, lng=lng,
                                          voice_transcript=transcript_hint, voice_ai_bypassed=True, actor="HUMAN_108_QUEUE")
    from app.core.chaos import get_chaos_state
    killed = (await get_chaos_state())["kill_voice_ai"]
    if not killed:
        background.add_task(_shadow_voice_update, incident["incident_id"], transcript_hint, language, audio_bytes)
    return {"voice_triage": {"bypassed": True, "latency_ms": 0, "queue_target": "HUMAN_108_QUEUE",
                             "provider": "BYPASS_0MS" if killed else "SHADOW_PENDING"}, "incident": tracking_response(incident)}


@router.post("/intake/web-sos")
async def intake_web_sos(payload: WebSosRequest, db: AsyncSession = Depends(get_db)):
    return tracking_response(await orchestrate_new_crash(
        db,
        source="WEB_SOS",
        lat=payload.lat,
        lng=payload.lng,
        trauma_type=payload.trauma_type,
        victim_count=payload.victim_count,
        voice_transcript=payload.note,
        actor="BYSTANDER_WEB_SOS",
    ))


@router.post("/iot/webhook")
async def iot_phase2_webhook(payload: SensorIntakeRequest, db: AsyncSession = Depends(get_db)):
    """Phase-2 Solar LoRaWAN & Steel/Mines i3MS truck telemetry webhook."""
    return tracking_response(await orchestrate_new_crash(
        db,
        source=payload.source if payload.source in {"LORA_SOS", "I3MS_TRUCK"} else "LORA_SOS",
        device_id=payload.device_id,
        lat=payload.lat,
        lng=payload.lng,
        mappls_eloc=payload.mappls_eloc,
        g_force=payload.g_force,
        confidence=payload.confidence,
        trauma_type=payload.trauma_type,
        victim_count=payload.victim_count,
        actor="PHASE2_IOT_GATEWAY",
    ))
