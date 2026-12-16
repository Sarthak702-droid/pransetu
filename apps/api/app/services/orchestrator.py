from datetime import datetime, timezone
import math
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.fsm import transition_incident
from app.core.ws import ws_manager
from app.db.models import AmbulanceUnit, Hospital, Incident
from app.db.redis_client import RedisStore, redis_store
from app.services.hospital_truth import select_best_hospital
from app.services.intake import infer_odisha_district
from app.services.rakshak import dispatch_rakshaks


def _nearest_available_ambulance(
    ambulances: list[AmbulanceUnit], lat: float, lng: float
) -> AmbulanceUnit | None:
    if not ambulances:
        return None
    avail = [a for a in ambulances if a.status == "AVAILABLE"]
    if not avail: return None
    avail.sort(key=lambda a: math.hypot(a.lat - lat, a.lng - lng))
    return avail[0]


async def orchestrate_new_crash(
    db: AsyncSession,
    *,
    source: str,
    lat: float,
    lng: float,
    device_id: str = "UNKNOWN",
    mappls_eloc: str = "",
    g_force: float = 0.0,
    confidence: float = 0.92,
    trauma_type: str = "HEAD",
    gcs_score: int = 7,
    victim_count: int = 1,
    voice_transcript: str = "",
    voice_ai_bypassed: bool = False,
    actor: str = "LAYER1_MACHINE",
    store: RedisStore = redis_store,
) -> dict[str, Any]:
    """
    End-to-End Stages 1 -> 3A -> 3B orchestration:
    1. Create Incident in DB (DETECTED -> TRIAGED)
    2. Parallel 3A: PostGIS 2km Rakshak dispatch (non-blocking)
    3. Parallel 3B: Nearest 108 Ambulance + Mappls/OSRM + 6h TTL Hospital Truth Router
    4. Broadcast live WebSocket alarms to /command, /ambulance, /hospital
    """
    district = infer_odisha_district(lat, lng)
    case_code = f"PS-{datetime.now(timezone.utc).strftime('%H%M')}-{uuid.uuid4().hex[:4].upper()}"

    incident = Incident(
        case_code=case_code,
        source=source,
        device_id=device_id,
        district=district,
        lat=lat,
        lng=lng,
        mappls_eloc=mappls_eloc,
        g_force=g_force,
        confidence=confidence,
        trauma_type=trauma_type,
        gcs_score=gcs_score,
        victim_count=victim_count,
        state="DETECTED",
        voice_transcript=voice_transcript,
        voice_ai_bypassed=voice_ai_bypassed,
    )
    db.add(incident)
    await db.flush()

    await transition_incident(
        db,
        incident,
        "TRIAGED",
        actor=actor,
        message=f"Crash ingested from {source} in {district} ({lat:.4f}, {lng:.4f}) · Trauma: {trauma_type}",
        meta={"g_force": g_force, "voice_ai_bypassed": voice_ai_bypassed},
    )

    # Reserve the unit before network operations. SKIP LOCKED prevents two simultaneous
    # incidents from dispatching the same crew. Never reuse an occupied ambulance.
    dy, dx = AmbulanceUnit.lat - lat, AmbulanceUnit.lng - lng
    ambs = list((await db.execute(select(AmbulanceUnit).where(AmbulanceUnit.status == "AVAILABLE").order_by(dy*dy+dx*dx).limit(1).with_for_update(skip_locked=True))).scalars().all())
    amb = _nearest_available_ambulance(ambs, lat, lng)
    if amb:
        amb.status = "ENROUTE"
        amb.active_incident_id = incident.id
        incident.assigned_ambulance_id = amb.id
        await transition_incident(db, incident, "AMBULANCE_ENROUTE", actor=amb.call_sign,
                                  message=f"108 Unit {amb.call_sign} dispatched; shadow AI and volunteer responses never block dispatch", force=True)
    else:
        await transition_incident(db, incident, incident.state, actor="DISPATCHER",
                                  message="No available 108 unit: dispatcher intervention required", force=True)
    await db.commit()
    await ws_manager.broadcast("HUMAN_108_QUEUE", {"incident_id": incident.id, "case_code": case_code, "ambulance": amb.call_sign if amb else None})

    rakshak_result = await dispatch_rakshaks(db, incident_id=incident.id, case_code=case_code,
                                           lat=lat, lng=lng, radius_m=2000, store=store)
    await transition_incident(db, incident, incident.state, actor="RAKSHAK_DISPATCHER",
                             message=f"Pinged {len(rakshak_result['pings'])} nearby Rakshaks; fallback at 30s, cascade at 45s", force=True)

    routing = await select_best_hospital(
        db, crash_lat=lat, crash_lng=lng, trauma_type=trauma_type, gcs_score=gcs_score, store=store
    )
    selected = routing["selected"]
    if selected:
        incident.locked_hospital_id = selected["hospital_id"]
        incident.route_eta_min = selected["eta_min"]
        incident.route_source = selected["source"]
        incident.route_polyline = selected["polyline"]

        notes = []
        for rej in routing["rejected"]:
            notes.append(f"REJECTED {rej['name']}: {', '.join(rej['rejected_reasons'])}")
        if routing["auto_ivr_triggered"]:
            notes.append(f"Auto-IVR confirmation requested; verified alternative: {selected['name']}")
        notes.append(
            f"LOCKED {selected['name']} | Score={selected['score']} | ETA={selected['eta_min']}m via {selected['source']}"
        )
        incident.routing_notes = notes

        await transition_incident(
            db,
            incident,
            "ER_LOCKED",
            actor="TRAUMA_ROUTER",
            message=f"Locked {selected['name']} (ETA {selected['eta_min']} min via {selected['source']})",
            meta={
                "hospital_id": selected["hospital_id"],
                "auto_ivr_triggered": routing["auto_ivr_triggered"],
                "rejected": [r["name"] for r in routing["rejected"]],
            },
        )

    else:
        incident.routing_notes = [f"REJECTED {r['name']}: {', '.join(r['rejected_reasons'])}" for r in routing["rejected"]] + ["No verified trauma ER. Awaiting explicit Auto-IVR confirmation; dispatcher alerted."]
        await transition_incident(db, incident, incident.state, actor="TRAUMA_ROUTER",
                                  message="No verified ER: Auto-IVR requested, do not treat a closed/stale hospital as ready", force=True)
        await ws_manager.broadcast("AUTO_IVR_REQUIRED", {"incident_id": incident.id, "candidates": [r["hospital_id"] for r in routing["rejected"]]})

    await db.commit()
    await db.refresh(incident)

    payload = {
        "incident_id": incident.id,
        "case_code": incident.case_code,
        "district": incident.district,
        "source": incident.source,
        "trauma_type": incident.trauma_type,
        "lat": incident.lat,
        "lng": incident.lng,
        "state": incident.state,
        "ambulance": amb.call_sign if amb else None,
        "hospital": selected,
        "rejected_hospitals": routing["rejected"],
        "auto_ivr_triggered": routing["auto_ivr_triggered"],
        "rakshak_pings": rakshak_result["pings"],
        "voice_ai_bypassed": voice_ai_bypassed,
    }
    await ws_manager.broadcast("INCIDENT_ORCHESTRATED", payload)
    if selected:
        await ws_manager.broadcast(
        "ER_PRE_ARRIVAL_ALARM",
        {
            "incident_id": incident.id,
            "case_code": incident.case_code,
            "hospital_id": selected["hospital_id"],
            "hospital_name": selected["name"],
            "eta_min": selected["eta_min"],
            "trauma_type": incident.trauma_type,
            "victim_count": incident.victim_count,
            "ambulance": amb.call_sign if amb else "OD-108-BHD-01",
            "auto_ivr_triggered": routing["auto_ivr_triggered"],
        },
    )
    return payload
