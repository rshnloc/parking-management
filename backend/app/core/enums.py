"""Domain enumerations for multi-floor parking infrastructure and operations."""

from enum import Enum


class FloorType(str, Enum):
    BASEMENT = "BASEMENT"
    GROUND = "GROUND"
    ELEVATED = "ELEVATED"
    ROOFTOP = "ROOFTOP"


class ZoneCategory(str, Enum):
    GENERAL = "GENERAL"
    EXPRESS = "EXPRESS"
    EV_HUB = "EV_HUB"
    ACCESSIBLE = "ACCESSIBLE"
    TWO_WHEELER = "TWO_WHEELER"
    VIP_PASS = "VIP_PASS"
    OVERSIZE = "OVERSIZE"


class SlotType(str, Enum):
    COMPACT = "COMPACT"
    STANDARD = "STANDARD"
    LARGE = "LARGE"
    EV_CHARGING = "EV_CHARGING"
    ACCESSIBLE = "ACCESSIBLE"
    MOTORCYCLE = "MOTORCYCLE"


class SlotStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    OCCUPIED = "OCCUPIED"
    RESERVED = "RESERVED"
    MAINTENANCE = "MAINTENANCE"
    FAULT = "FAULT"


class VehicleCategory(str, Enum):
    MOTORCYCLE = "MOTORCYCLE"
    COMPACT = "COMPACT"
    SEDAN = "SEDAN"
    SUV = "SUV"
    VAN = "VAN"
    EV = "EV"
    ACCESSIBLE = "ACCESSIBLE"


class TicketStatus(str, Enum):
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    LOST_SETTLED = "LOST_SETTLED"


class ReservationStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    CHECKED_IN = "CHECKED_IN"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class PassTier(str, Enum):
    COMMUTER = "COMMUTER"
    EV_PRIORITY = "EV_PRIORITY"
    FLEET = "FLEET"
    ALL_ACCESS = "ALL_ACCESS"


class ChargerStatus(str, Enum):
    IDLE = "IDLE"
    CHARGING = "CHARGING"
    THROTTLED = "THROTTLED"
    OFFLINE = "OFFLINE"


class GateDirection(str, Enum):
    ENTRY = "ENTRY"
    EXIT = "EXIT"
    BI_DIRECTIONAL = "BI_DIRECTIONAL"


class GateStatus(str, Enum):
    OPERATIONAL = "OPERATIONAL"
    OPEN_OVERRIDE = "OPEN_OVERRIDE"
    LOCKED = "LOCKED"
    FAULT = "FAULT"


class MaintenancePriority(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class MaintenanceStatus(str, Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"


class AlertSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class TelemetryEventType(str, Enum):
    VEHICLE_ENTERED = "VEHICLE_ENTERED"
    VEHICLE_EXITED = "VEHICLE_EXITED"
    SLOT_RELOCATED = "SLOT_RELOCATED"
    RESERVATION_CREATED = "RESERVATION_CREATED"
    RESERVATION_CHECKED_IN = "RESERVATION_CHECKED_IN"
    EV_CHARGE_STARTED = "EV_CHARGE_STARTED"
    EV_CHARGE_STOPPED = "EV_CHARGE_STOPPED"
    SENSOR_FAULT = "SENSOR_FAULT"
    SENSOR_RECOVERED = "SENSOR_RECOVERED"
    MAINTENANCE_OPENED = "MAINTENANCE_OPENED"
    MAINTENANCE_RESOLVED = "MAINTENANCE_RESOLVED"
    GATE_ACTION = "GATE_ACTION"
    SURGE_PRICING_ACTIVE = "SURGE_PRICING_ACTIVE"
