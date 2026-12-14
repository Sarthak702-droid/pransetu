from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Incident, IncidentTimelineEvent

VALID_STATES = [
    "DETECTED",
    "TRIAGED",
    "RAKSHAK_PINGED",
    "AMBULANCE_ENROUTE",
    "ER_LOCKED",
    "ADMITTED",
    "EDAR_DRAFTED",
    "VERIFIED",
    "TMS_PAID",
]

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "DETECTED": {"TRIAGED", "RAKSHAK_PINGED", "AMBULANCE_ENROUTE", "ER_LOCKED"},
    "TRIAGED": {"RAKSHAK_PINGED", "AMBULANCE_ENROUTE", "ER_LOCKED"},
    "RAKSHAK_PINGED": {"AMBULANCE_ENROUTE", "ER_LOCKED", "ADMITTED"},
    "AMBULANCE_ENROUTE": {"ER_LOCKED", "ADMITTED"},
    "ER_LOCKED": {"AMBULANCE_ENROUTE", "ADMITTED"},
    "ADMITTED": {"EDAR_DRAFTED", "VERIFIED"},
    "EDAR_DRAFTED": {"VERIFIED", "TMS_PAID"},
    "VERIFIED": {"TMS_PAID"},
    "TMS_PAID": set(),
}


async def transition_incident(
    db: AsyncSession,
    incident: Incident,
    new_state: str,
    actor: str,
    message: str,
    meta: dict[str, Any] | None = None,
    force: bool = False,
) -> IncidentTimelineEvent:
    """Advance incident FSM state and append an immutable timeline audit row."""
    if new_state not in VALID_STATES:
        raise ValueError(f"Unknown FSM state: {new_state}")
    if not force and new_state != incident.state:
        allowed = ALLOWED_TRANSITIONS.get(incident.state, set())
        if new_state not in allowed:
            raise ValueError(f"Invalid transition {incident.state} -> {new_state}")
    incident.state = new_state
    event = IncidentTimelineEvent(
        incident_id=incident.id,
        stage=new_state,
        actor=actor,
        message=message,
        meta=meta or {},
    )
    db.add(event)
    return event
