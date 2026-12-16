import json
from typing import Any
from fastapi import WebSocket


class ConnectionManager:
    """Broadcasts live incidents, pre-arrival ER alarms, Chaos events & Rakshak pings."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, event_type: str, payload: dict[str, Any]) -> None:
        message = json.dumps({"type": event_type, "payload": payload})
        dead: list[WebSocket] = []
        for connection in list(self.active_connections):
            try:
                actor = getattr(connection.state, "actor", {})
                if actor.get("role") in {"MAINTAINER", "COLLECTOR"}: continue
                # Broadcast invalidation only; sensitive case data is fetched through scoped APIs.
                safe = {}
                if event_type == "ER_PRE_ARRIVAL_ALARM":
                    if actor.get("role") == "HOSPITAL_ER" and actor.get("facility_id") == payload.get("hospital_id"):
                        safe = {k: payload.get(k) for k in ["case_code", "hospital_name", "eta_min", "trauma_type", "auto_ivr_triggered"]}
                    else: continue
                if event_type == "AUTO_IVR_REQUIRED" and actor.get("facility_id") in payload.get("candidates", []):
                    safe = {"confirmation_required": True}
                await connection.send_text(json.dumps({"type": event_type, "payload": safe}))
            except Exception:
                dead.append(connection)
        for conn in dead:
            self.disconnect(conn)


ws_manager = ConnectionManager()
