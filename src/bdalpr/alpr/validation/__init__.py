"""Rule-based validation for Bangladesh registration marks."""

from bdalpr.alpr.validation.bangladesh_plate import (
    BangladeshPlateValidator,
    PlateValidationResult,
    PlateValidationStatus,
    build_official_2022_validator,
)

__all__ = [
    "BangladeshPlateValidator",
    "PlateValidationResult",
    "PlateValidationStatus",
    "build_official_2022_validator",
]
