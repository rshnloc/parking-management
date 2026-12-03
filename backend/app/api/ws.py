"""WebSocket live stream endpoint for real-time garage telemetry and state updates."""

from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.events import event_hub

router = APIRouter(tags=["Live Stream"])


@router.websocket("/ws/live")
async def live_stream(websocket: WebSocket):
    await event_hub.connect(websocket)
    try:
        await websocket.send_json(
            {
                "event_type": "CONNECTED",
                "payload": {"recent_events": event_hub.get_recent_events(15)},
            }
        )
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event_type": "PONG", "payload": {}})
    except WebSocketDisconnect:
        await event_hub.disconnect(websocket)
    except Exception:
        await event_hub.disconnect(websocket)
