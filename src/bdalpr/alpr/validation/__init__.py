"""Rule-based validation for Bangladesh registration marks."""

from bdalpr.alpr.validation.bangladesh_plate import (
    BangladeshPlateValidator,
    PlateValidationResult,
    PlateValidationStatus,
)

__all__ = [
    "BangladeshPlateValidator",
    "PlateValidationResult",
    "PlateValidationStatus",
]
