"""Core package exports."""

from app.core.config import settings
from app.core.events import event_hub

__all__ = ["settings", "event_hub"]
