"""In-memory WebSocket connection hub and event broadcaster."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Set

from fastapi import WebSocket


class LiveEventHub:
    """Manages active WebSocket clients and broadcasts structured operational events."""

    def __init__(self) -> None:
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._recent_events: List[Dict[str, Any]] = []
        self._max_history = 100

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)

    @property
    def active_client_count(self) -> int:
        return len(self._connections)

    def get_recent_events(self, limit: int = 30) -> List[Dict[str, Any]]:
        return list(self._recent_events[-limit:])

    async def broadcast(self, event_type: str, payload: Dict[str, Any]) -> None:
        envelope = {
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        self._recent_events.append(envelope)
        if len(self._recent_events) > self._max_history:
            self._recent_events = self._recent_events[-self._max_history :]

        if not self._connections:
            return

        message = json.dumps(envelope, default=str)
        stale: List[WebSocket] = []
        async with self._lock:
            targets = list(self._connections)

        for ws in targets:
            try:
                await ws.send_text(message)
            except Exception:
                stale.append(ws)

        if stale:
            async with self._lock:
                for ws in stale:
                    self._connections.discard(ws)

    def broadcast_sync(self, event_type: str, payload: Dict[str, Any]) -> None:
        """Schedule broadcast safely when invoked from synchronous route or service context."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.broadcast(event_type, payload))
        except RuntimeError:
            # No running event loop (e.g., unit tests or CLI seeding)
            envelope = {
                "event_type": event_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "payload": payload,
            }
            self._recent_events.append(envelope)
            if len(self._recent_events) > self._max_history:
                self._recent_events = self._recent_events[-self._max_history :]


event_hub = LiveEventHub()
