"""Domain exceptions mapped cleanly to HTTP error responses."""


class ParkingDomainError(Exception):
    """Base exception for parking management domain errors."""

    status_code: int = 400
    error_code: str = "PARKING_ERROR"

    def __init__(self, message: str, detail: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail or {}


class EntityNotFoundError(ParkingDomainError):
    status_code = 404
    error_code = "ENTITY_NOT_FOUND"


class SlotUnavailableError(ParkingDomainError):
    status_code = 409
    error_code = "SLOT_UNAVAILABLE"


class ReservationConflictError(ParkingDomainError):
    status_code = 409
    error_code = "RESERVATION_CONFLICT"


class InvalidStateTransitionError(ParkingDomainError):
    status_code = 422
    error_code = "INVALID_STATE_TRANSITION"


class MaintenanceLockError(ParkingDomainError):
    status_code = 409
    error_code = "MAINTENANCE_LOCKED"


class CapacityExceededError(ParkingDomainError):
    status_code = 422
    error_code = "CAPACITY_EXCEEDED"


class ValidationDomainError(ParkingDomainError):
    status_code = 422
    error_code = "VALIDATION_ERROR"
