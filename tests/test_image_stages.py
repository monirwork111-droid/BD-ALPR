"""Tests for deterministic classical image-stage utilities."""
from __future__ import annotations

import io
import pytest
from PIL import Image

from bdalpr.alpr.image_stages import (
    ImageStageError,
    assess_image_quality,
    enhance_plate_image,
    rectify_plate_image,
)


def _image_bytes(size=(400, 120), color=(220, 220, 220)) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, color).save(output, format="PNG")
    return output.getvalue()


def test_quality_report_has_explicit_uncalibrated_method_and_issue_flags():
    report = assess_image_quality(_image_bytes())
    assert report.width == 400
    assert report.height == 120
    assert 0 <= report.quality_score <= 1
    assert report.usable is False
    assert "low_contrast" in report.issues
    assert report.as_dict()["calibrated"] is False


def test_enhancement_preserves_source_hash_and_emits_valid_png():
    source = _image_bytes(color=(100, 120, 140))
    result = enhance_plate_image(source)
    assert result.source_sha256
    assert result.output_sha256 != result.source_sha256
    with Image.open(io.BytesIO(result.image_bytes)) as enhanced:
        assert enhanced.format == "PNG"
        assert enhanced.size == (400, 120)


def test_rectification_accepts_ordered_normalized_corners():
    source = _image_bytes()
    result = rectify_plate_image(source, [(0.1, 0.2), (0.9, 0.2), (0.9, 0.8), (0.1, 0.8)])
    with Image.open(io.BytesIO(result.image_bytes)) as rectified:
        assert rectified.size == (640, 160)
    assert result.parameters["corner_order"] == "tl,tr,br,bl"


@pytest.mark.parametrize("corners", [
    [(0, 0), (2, 0), (1, 1), (0, 1)],
    [(0, 0), (1, 0), (1, 1)],
    [(0, 0), (0, 0), (0, 0), (0, 0)],
])
def test_rectification_rejects_bad_corner_geometry(corners):
    with pytest.raises(ImageStageError):
        rectify_plate_image(_image_bytes(), corners)


def test_enhancement_rejects_extreme_parameters():
    with pytest.raises(ImageStageError):
        enhance_plate_image(_image_bytes(), contrast=5.0)
