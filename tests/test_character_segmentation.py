"""Tests for conservative connected-component character region proposals."""
from __future__ import annotations

import io

import pytest
from PIL import Image, ImageDraw

from bdalpr.alpr.character_segmentation import CharacterProposalError, propose_character_regions


def _plate():
    image = Image.new("L", (320, 100), 245)
    draw = ImageDraw.Draw(image)
    for x in (50, 100, 150, 200):
        draw.rectangle((x, 25, x + 12, 75), fill=20)
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


def test_character_proposals_detect_separate_foreground_components_and_emit_crops():
    result = propose_character_regions(_plate(), threshold=180, minimum_component_area=20)
    assert result.status == "proposals_available"
    assert result.learned_detector is False
    assert len(result.regions) == 4
    assert all(region.crop_png.startswith(b"\x89PNG") for region in result.regions)
    assert [region.x for region in result.regions] == sorted(region.x for region in result.regions)


def test_blank_plate_returns_review_status_not_fake_character_boxes():
    stream = io.BytesIO()
    Image.new("L", (320, 100), 245).save(stream, "PNG")
    result = propose_character_regions(stream.getvalue())
    assert result.regions == ()
    assert result.status == "review_required_no_components"


def test_character_proposal_rejects_tiny_plate_crop():
    stream = io.BytesIO()
    Image.new("L", (5, 5), 255).save(stream, "PNG")
    with pytest.raises(CharacterProposalError):
        propose_character_regions(stream.getvalue())
