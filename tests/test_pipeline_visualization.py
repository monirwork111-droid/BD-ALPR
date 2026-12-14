from __future__ import annotations

import pytest
from uuid import UUID, uuid4
from PIL import Image

from bdalpr.pipeline.visualization import (
    StageVisualization,
    VisualizationValidationError,
    render_stage_overlay,
    validate_stage_visualization,
)


def payload():
    return {
        "schema_version": 1,
        "coordinate_space": "normalized",
        "image_asset_id": str(uuid4()),
        "image_sha256": "a" * 64,
        "boxes": [{"label": "plate", "x": 0.1, "y": 0.2, "width": 0.5, "height": 0.3, "confidence": 0.98}],
        "polygons": [{"label": "plate_outline", "points": [{"x": 0.1, "y": 0.2}, {"x": 0.6, "y": 0.2}, {"x": 0.6, "y": 0.5}]}],
        "keypoints": [{"label": "top_left", "x": 0.1, "y": 0.2}],
    }


def test_visualization_round_trip_and_normalized_overlay_rendering():
    visualization = StageVisualization.from_mapping(payload())
    assert visualization.to_dict()["image_sha256"] == "a" * 64
    source = Image.new("RGB", (100, 80), "black")
    rendered = render_stage_overlay(source, visualization, image_sha256="a" * 64)
    assert rendered.size == source.size
    assert source.getpixel((10, 16)) == (0, 0, 0)
    assert rendered != source


@pytest.mark.parametrize(
    "change",
    [
        {"coordinate_space": "pixels"},
        {"image_sha256": "not-a-digest"},
        {"image_asset_id": "asset-not-a-uuid"},
        {"boxes": [{"label": "plate", "x": 0.8, "y": 0.2, "width": 0.5, "height": 0.3}]},
        {"boxes": [{"label": "plate", "x": float("nan"), "y": 0.2, "width": 0.2, "height": 0.2}]},
        {"polygons": [{"label": "outline", "points": [{"x": 0.1, "y": 0.2}]}]},
        {"keypoints": [{"label": "", "x": 0.1, "y": 0.2}]},
    ],
)
def test_visualization_rejects_malformed_geometry(change):
    value = payload()
    value.update(change)
    with pytest.raises(VisualizationValidationError):
        StageVisualization.from_mapping(value)


def test_not_implemented_or_skipped_stage_cannot_claim_visual_evidence():
    with pytest.raises(VisualizationValidationError, match="Only completed"):
        validate_stage_visualization({"visualization": payload()}, "not_implemented")
    with pytest.raises(VisualizationValidationError, match="Only completed"):
        validate_stage_visualization({"visualization": payload()}, "skipped")


def test_completed_stage_may_have_no_visualization_yet():
    assert validate_stage_visualization({}, "completed") is None


def test_stage_result_contract_rejects_evidence_on_unimplemented_stage():
    from bdalpr.pipeline.contracts import StageResult, StageStatus

    with pytest.raises(VisualizationValidationError, match="Only completed"):
        StageResult(
            stage_key="vehicle_detection",
            status=StageStatus.NOT_IMPLEMENTED,
            error_code="not_implemented",
            data={"visualization": payload()},
        )


def test_stage_result_contract_accepts_evidence_on_completed_stage():
    from bdalpr.pipeline.contracts import StageResult, StageStatus

    result = StageResult(
        stage_key="plate_detection",
        status=StageStatus.COMPLETED,
        data={"visualization": payload()},
    )
    assert str(UUID(result.data["visualization"]["image_asset_id"])) == result.data["visualization"]["image_asset_id"]


def test_api_stage_schemas_reject_visual_evidence_for_noncompleted_states():
    from pydantic import ValidationError

    from bdalpr.backend.schemas import PipelineStageResultCreate, StageExecutionCreate

    base = payload()
    with pytest.raises(ValidationError, match="Only completed"):
        StageExecutionCreate(
            stage_index=0,
            module_key="vehicle_detection",
            status="not_implemented",
            data={"visualization": base},
        )
    with pytest.raises(ValidationError, match="Only completed"):
        PipelineStageResultCreate(
            stage_index=0,
            module_key="vehicle_detection",
            status="skipped",
            data={"visualization": base},
        )


def test_api_stage_schemas_accept_valid_completed_visual_evidence():
    from bdalpr.backend.schemas import PipelineStageResultCreate

    stage = PipelineStageResultCreate(
        stage_index=2,
        module_key="plate_detection",
        status="completed",
        data={"visualization": payload()},
    )
    assert stage.data["visualization"]["schema_version"] == 1


def test_overlay_renderer_rejects_image_hash_mismatch():
    visualization = StageVisualization.from_mapping(payload())
    with pytest.raises(VisualizationValidationError, match="SHA-256"):
        render_stage_overlay(
            Image.new("RGB", (20, 20)),
            visualization,
            image_sha256="b" * 64,
        )


def test_visualization_requires_canonical_registered_asset_uuid():
    value = payload()
    value["image_asset_id"] = "asset-123"
    with pytest.raises(VisualizationValidationError, match="UUID"):
        StageVisualization.from_mapping(value)
