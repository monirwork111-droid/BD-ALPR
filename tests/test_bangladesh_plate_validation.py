"""Tests for conservative Bangladesh registration-mark syntax validation."""

from __future__ import annotations

from bdalpr.alpr.validation import (
    BangladeshPlateValidator,
    PlateValidationStatus,
)


def _validator() -> BangladeshPlateValidator:
    return BangladeshPlateValidator(
        known_areas={"ঢাকা মেট্রো", "চট্টগ্রাম"},
        known_class_codes={"গ", "ক", "খ"},
    )


def test_current_two_line_bangla_plate_is_accepted() -> None:
    result = _validator().validate("ঢাকা মেট্রো-গ", "১১-১২২৯")
    assert result.status is PlateValidationStatus.ACCEPTED
    assert result.normalized_plate == "ঢাকা মেট্রো-গ ১১-১২২৯"
    assert result.registration_area == "ঢাকা মেট্রো"
    assert result.vehicle_class == "গ"
    assert result.series_ascii == "11"
    assert result.serial_ascii == "1229"


def test_ascii_digits_are_normalized_but_require_review() -> None:
    result = _validator().validate("ঢাকা মেট্রো-গ", "11-1229")
    assert result.status is PlateValidationStatus.REVIEW_REQUIRED
    assert result.normalized_plate == "ঢাকা মেট্রো-গ ১১-১২২৯"
    assert "western_series_digits" in result.warnings
    assert "western_serial_digits" in result.warnings


def test_unknown_area_and_class_are_not_auto_accepted() -> None:
    result = _validator().validate("অজানা-ঙ", "১১-১২২৯")
    assert result.status is PlateValidationStatus.REVIEW_REQUIRED
    assert "unknown_registration_area" in result.warnings
    assert "unknown_vehicle_class" in result.warnings


def test_invalid_series_or_serial_is_rejected() -> None:
    assert _validator().validate("ঢাকা মেট্রো-গ", "০০-১২২৯").status is PlateValidationStatus.REJECTED
    assert _validator().validate("ঢাকা মেট্রো-গ", "১১-০০০০").status is PlateValidationStatus.REJECTED
    assert _validator().validate("ঢাকা মেট্রো-গ", "১০০-১২২৯").status is PlateValidationStatus.REJECTED


def test_historical_or_nonstandard_single_line_layout_requires_review() -> None:
    result = _validator().validate_text("ঢাকা মেট্রো গ ১২৩৪")
    assert result.status is PlateValidationStatus.REVIEW_REQUIRED
    assert result.normalized_plate is None


def test_missing_area_class_or_second_line_requires_review() -> None:
    assert _validator().validate("", "১১-১২২৯").status is PlateValidationStatus.REVIEW_REQUIRED
    assert _validator().validate("ঢাকা মেট্রো-", "১১-১২২৯").status is PlateValidationStatus.REVIEW_REQUIRED
    assert _validator().validate("ঢাকা মেট্রো-গ", "").status is PlateValidationStatus.REVIEW_REQUIRED


def test_ascii_legacy_class_code_is_review_only() -> None:
    result = _validator().validate("DHAKA-GA", "11-1229")
    assert result.status is PlateValidationStatus.REVIEW_REQUIRED
    assert "legacy_ascii_vehicle_class" in result.warnings



def test_mixed_digit_scripts_are_never_auto_accepted() -> None:
    result = _validator().validate("ঢাকা মেট্রো-গ", "১1-১২2৯")
    assert result.status is PlateValidationStatus.REVIEW_REQUIRED
    assert "mixed_series_digit_scripts" in result.warnings
    assert "mixed_serial_digit_scripts" in result.warnings


def test_unconfigured_catalogues_require_review() -> None:
    result = BangladeshPlateValidator().validate("ঢাকা মেট্রো-গ", "১১-১২২৯")
    assert result.status is PlateValidationStatus.REVIEW_REQUIRED
    assert "registration_area_catalogue_not_configured" in result.warnings
    assert "vehicle_class_catalogue_not_configured" in result.warnings
