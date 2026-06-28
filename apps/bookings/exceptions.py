"""Booking domain exceptions."""


class BookingError(Exception):
    """Base class for booking domain errors."""


class BookingConflict(BookingError):
    """Raised when one or more requested slots are already taken.

    Carries a user-friendly message and, optionally, suggested alternatives
    (see :func:`apps.bookings.services.suggest_alternatives`).
    """

    def __init__(self, message: str, alternatives: dict | None = None):
        super().__init__(message)
        self.message = message
        self.alternatives = alternatives or {}


class InvalidTransition(BookingError):
    """Raised when a booking status transition is not allowed (see §2.5)."""
