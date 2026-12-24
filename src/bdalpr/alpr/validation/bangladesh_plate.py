"""Conservative parser for the current two-line Bangladesh registration-mark layout.

The parser validates syntax and configured catalogues only. It is not a BRTA
ownership lookup and must not be used as proof that a vehicle is legally registered.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection
from dataclasses import dataclass
from enum import StrEnum

from bdalpr.alpr.validation.catalogues import (
    CATALOGUE_VERSION,
    REGISTRATION_AREAS_2022,
    REGISTRATION_AREA_ALIASES_2022,
    VEHICLE_CLASS_CODES_2022,
    VEHICLE_CLASS_SERIES_RANGES_2022,
)


_BANGLA_TO_ASCII = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_ASCII_TO_BANGLA = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_ASCII_DIGITS = re.compile(r"^[0-9]+$")
_LEGACY_CLASS = re.compile(r"^[A-Z]{1,3}$")


class PlateValidationStatus(StrEnum):
    ACCEPTED = "accepted"
    REVIEW_REQUIRED = "review_required"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class PlateValidationResult:
    status: PlateValidationStatus
    normalized_plate: str | None
    registration_area: str | None
    vehicle_class: str | None
    series_ascii: str | None
    serial_ascii: str | None
    warnings: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()


class BangladeshPlateValidator:
    """Validate the current four-part, two-line plate syntax conservatively."""

    def __init__(
        self,
        *,
        known_areas: Collection[str] | None = None,
        known_class_codes: Collection[str] | None = None,
        allow_ascii_legacy_class: bool = True,
        area_aliases: dict[str, str] | None = None,
        class_series_ranges: dict[str, tuple[int, int]] | None = None,
        catalogue_version: str | None = None,
    ) -> None:
        self._known_areas = (
            frozenset(_normalize_text(value) for value in known_areas)
            if known_areas is not None
            else None
        )
        self._known_class_codes = (
            frozenset(_normalize_text(value) for value in known_class_codes)
            if known_class_codes is not None
            else None
        )
        self._allow_ascii_legacy_class = allow_ascii_legacy_class
        self._area_aliases = {
            _normalize_text(alias): _normalize_text(canonical)
            for alias, canonical in (area_aliases or {}).items()
        }
        self.catalogue_version = catalogue_version
        self._class_series_ranges = dict(class_series_ranges or {})

    def validate(self, first_line: str, second_line: str) -> PlateValidationResult:
        """Validate area-class on line one and two-digit-series/four-digit-serial on line two."""
        first = _normalize_text(first_line)
        second = _normalize_text(second_line)
        if not first or not second:
            return _review_result("both registration-mark lines are required.")

        if "-" not in first:
            return _review_result("first line does not contain the area/class separator.")
        area, class_code = (part.strip() for part in first.rsplit("-", 1))
        area = self._area_aliases.get(area, area)
        if not area or not class_code:
            return _review_result("registration area or vehicle class is missing.")

        warnings: list[str] = []
        if not _is_bangla_letter_code(class_code):
            if self._allow_ascii_legacy_class and _LEGACY_CLASS.fullmatch(class_code):
                warnings.append("legacy_ascii_vehicle_class")
            else:
                return _rejected_result(
                    "vehicle class must use a supported Bangla letter code."
                )

        if "-" not in second:
            return _review_result("second line does not contain the series/serial separator.")
        series_text, serial_text = (part.strip() for part in second.rsplit("-", 1))
        warnings.extend(_digit_script_warnings(series_text, "series"))
        warnings.extend(_digit_script_warnings(serial_text, "serial"))
        series_ascii = series_text.translate(_BANGLA_TO_ASCII)
        serial_ascii = serial_text.translate(_BANGLA_TO_ASCII)
        if not _ASCII_DIGITS.fullmatch(series_ascii):
            return _rejected_result("series must contain exactly two Bengali or ASCII digits.")
        if not _ASCII_DIGITS.fullmatch(serial_ascii):
            return _rejected_result("serial must contain exactly four Bengali or ASCII digits.")
        if len(series_ascii) != 2 or len(serial_ascii) != 4:
            return _rejected_result("series must be two digits and serial must be four digits.")

        if series_text == series_ascii:
            warnings.append("western_series_digits")
        if serial_text == serial_ascii:
            warnings.append("western_serial_digits")
        if not 1 <= int(series_ascii) <= 99:
            return _rejected_result("series number must be between 01 and 99.")
        if 1 <= int(series_ascii) <= 10:
            warnings.append("reserved_legacy_replacement_series")
        if not 1 <= int(series_ascii) <= 10 and class_code in self._class_series_ranges:
            minimum, maximum = self._class_series_ranges[class_code]
            if not minimum <= int(series_ascii) <= maximum:
                return _rejected_result(
                    f"series for vehicle class {class_code} must be between "
                    f"{minimum:02d} and {maximum:02d}."
                )
        if not 1 <= int(serial_ascii) <= 9999:
            return _rejected_result("vehicle serial must be between 0001 and 9999.")

        if self._known_areas is None:
            warnings.append("registration_area_catalogue_not_configured")
        elif area not in self._known_areas:
            warnings.append("unknown_registration_area")
        if self._known_class_codes is None:
            warnings.append("vehicle_class_catalogue_not_configured")
        elif class_code not in self._known_class_codes:
            warnings.append("unknown_vehicle_class")

        normalized = (
            f"{area}-{class_code} "
            f"{series_ascii.translate(_ASCII_TO_BANGLA)}-"
            f"{serial_ascii.translate(_ASCII_TO_BANGLA)}"
        )
        return PlateValidationResult(
            status=(
                PlateValidationStatus.REVIEW_REQUIRED
                if warnings
                else PlateValidationStatus.ACCEPTED
            ),
            normalized_plate=normalized,
            registration_area=area,
            vehicle_class=class_code,
            series_ascii=series_ascii,
            serial_ascii=serial_ascii,
            warnings=tuple(warnings),
        )

    def validate_text(self, plate_text: str) -> PlateValidationResult:
        """Parse a two-line OCR transcription; unknown historical layouts go to review."""
        lines = [_normalize_text(line) for line in plate_text.splitlines() if line.strip()]
        if len(lines) != 2:
            return _review_result(
                "plate layout is not the supported two-line format; manual review is required."
            )
        return self.validate(lines[0], lines[1])


def _normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFC", value or "")
    value = value.replace("–", "-").replace("—", "-").replace("−", "-")
    return " ".join(value.split())


def _is_bangla_letter_code(value: str) -> bool:
    return len(value) == 1 and all(
        "\u0980" <= character <= "\u09ff"
        and unicodedata.category(character).startswith("L")
        for character in value
    )


def _review_result(message: str) -> PlateValidationResult:
    return PlateValidationResult(
        status=PlateValidationStatus.REVIEW_REQUIRED,
        normalized_plate=None,
        registration_area=None,
        vehicle_class=None,
        series_ascii=None,
        serial_ascii=None,
        warnings=("unsupported_or_incomplete_plate_layout",),
        errors=(message,),
    )


def _rejected_result(message: str) -> PlateValidationResult:
    return PlateValidationResult(
        status=PlateValidationStatus.REJECTED,
        normalized_plate=None,
        registration_area=None,
        vehicle_class=None,
        series_ascii=None,
        serial_ascii=None,
        errors=(message,),
    )



def _digit_script_warnings(value: str, field: str) -> tuple[str, ...]:
    ascii_digits = any("0" <= character <= "9" for character in value)
    bangla_digits = any("০" <= character <= "৯" for character in value)
    if ascii_digits and bangla_digits:
        return (f"mixed_{field}_digit_scripts",)
    if ascii_digits:
        return (f"western_{field}_digits",)
    return ()



def build_official_2022_validator() -> BangladeshPlateValidator:
    """Create a validator using the Sixth/Seventh Schedule 2022 catalogues."""
    return BangladeshPlateValidator(
        known_areas=REGISTRATION_AREAS_2022,
        known_class_codes=VEHICLE_CLASS_CODES_2022,
        area_aliases=REGISTRATION_AREA_ALIASES_2022,
        class_series_ranges=VEHICLE_CLASS_SERIES_RANGES_2022,
        catalogue_version=CATALOGUE_VERSION,
    )
