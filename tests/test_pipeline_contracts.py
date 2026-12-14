"""Tests for the 14-stage registry and fail-closed pipeline runner."""

from __future__ import annotations

import pytest

from bdalpr.alpr.validation import BangladeshPlateValidator
from bdalpr.pipeline import (
    PipelineContext,
    PipelineRunner,
    StageDefinition,
    StageRegistry,
    StageResult,
    StageStatus,
    build_default_registry,
)


def _complete(
    stage: StageDefinition,
    context: PipelineContext,
    previous: dict[str, StageResult],
) -> StageResult:
    return StageResult(
        stage_key=stage.key,
        status=StageStatus.COMPLETED,
        input_ref=context.asset_ref,
        output_ref=f"memory://{stage.key}",
        confidence=0.99,
        quality=0.98,
        model_version="test-model-1",
    )


def test_default_registry_contains_all_fourteen_independent_modules() -> None:
    registry = build_default_registry()
    assert len(registry.stages) == 14
    assert tuple(stage.index for stage in registry.stages) == tuple(range(14))
    assert len({stage.key for stage in registry.stages}) == 14


def test_default_runner_reports_missing_modules_instead_of_fake_success() -> None:
    report = PipelineRunner(build_default_registry()).run(PipelineContext("asset://source"))
    assert report.status is StageStatus.NOT_IMPLEMENTED
    assert report.not_implemented_count == 1
    assert report.by_stage["vehicle_detection"].status is StageStatus.NOT_IMPLEMENTED
    assert report.by_stage["vehicle_detection"].error_code == "not_implemented"
    assert report.by_stage["vehicle_tracking"].status is StageStatus.SKIPPED
    assert len(report.results) == 14


def test_registered_modules_run_and_dependencies_are_enforced() -> None:
    registry = build_default_registry()
    registry.register("vehicle_detection", _complete)
    registry.register("vehicle_tracking", _complete)
    registry.register("plate_detection", _complete)
    report = PipelineRunner(registry).run(PipelineContext("asset://source"))
    assert report.by_stage["vehicle_detection"].status is StageStatus.COMPLETED
    assert report.by_stage["vehicle_tracking"].status is StageStatus.COMPLETED
    assert report.by_stage["plate_detection"].status is StageStatus.COMPLETED
    assert report.by_stage["plate_corner_detection"].status is StageStatus.NOT_IMPLEMENTED
    assert report.by_stage["plate_rectification"].status is StageStatus.SKIPPED


def test_handler_failure_is_isolated_and_downstream_is_blocked() -> None:
    registry = build_default_registry()

    def fail(
        stage: StageDefinition,
        context: PipelineContext,
        previous: dict[str, StageResult],
    ) -> StageResult:
        raise RuntimeError("model unavailable")

    registry.register("vehicle_detection", fail)
    report = PipelineRunner(registry).run(PipelineContext("asset://source"))
    assert report.by_stage["vehicle_detection"].status is StageStatus.FAILED
    assert report.by_stage["vehicle_detection"].error_code == "stage_execution_failed"
    assert report.by_stage["vehicle_tracking"].status is StageStatus.SKIPPED
    assert report.by_stage["plate_detection"].status is StageStatus.SKIPPED
    assert report.status is StageStatus.FAILED


def test_stage_confidence_and_quality_must_be_finite_and_bounded() -> None:
    with pytest.raises(ValueError):
        StageResult("x", StageStatus.COMPLETED, confidence=1.1)
    with pytest.raises(ValueError):
        StageResult("x", StageStatus.COMPLETED, quality=float("nan"))
    with pytest.raises(ValueError):
        StageResult("x", StageStatus.FAILED)


def test_registry_rejects_unknown_or_out_of_order_dependencies() -> None:
    with pytest.raises(ValueError):
        StageRegistry((StageDefinition("first", "First", 0, ("missing",)),))
    with pytest.raises(ValueError):
        StageRegistry(
            (
                StageDefinition("first", "First", 0, ("later",)),
                StageDefinition("later", "Later", 1),
            )
        )


def test_registry_rejects_duplicate_handlers() -> None:
    registry = build_default_registry()
    registry.register("vehicle_detection", _complete)
    with pytest.raises(ValueError):
        registry.register("vehicle_detection", _complete)


def test_bangladesh_plate_validation_handler_consumes_ocr_fusion_output() -> None:
    registry = build_default_registry(
        BangladeshPlateValidator(
            known_areas={"ঢাকা মেট্রো"},
            known_class_codes={"গ"},
        )
    )
    upstream_keys = (
        "vehicle_detection",
        "vehicle_tracking",
        "plate_detection",
        "plate_corner_detection",
        "plate_rectification",
        "image_quality",
        "image_enhancement",
        "character_detection",
        "bangla_ocr",
        "digit_ocr",
    )
    for key in upstream_keys:
        registry.register(key, _complete)

    def fused_ocr(
        stage: StageDefinition,
        context: PipelineContext,
        previous: dict[str, StageResult],
    ) -> StageResult:
        return StageResult(
            stage_key=stage.key,
            status=StageStatus.COMPLETED,
            input_ref=context.asset_ref,
            output_ref="memory://ocr-fusion",
            data={"line1": "ঢাকা মেট্রো-গ", "line2": "১১-১২২৯"},
        )

    registry.register("ocr_fusion", fused_ocr)
    report = PipelineRunner(registry).run(PipelineContext("asset://source"))
    result = report.by_stage["bangladesh_plate_validation"]
    assert result.status is StageStatus.COMPLETED
    assert result.output_ref == "ঢাকা মেট্রো-গ ১১-১২২৯"
    assert result.data["validation_status"] == "accepted"
    assert result.metrics["error_count"] == 0
