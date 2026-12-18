"""Default 14-module registry and fail-closed pipeline orchestration."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from time import perf_counter

from base64 import b64encode\n\nfrom bdalpr.alpr.character_segmentation import propose_character_regions\nfrom bdalpr.alpr.image_stages import assess_image_quality, enhance_plate_image, rectify_plate_image
from bdalpr.alpr.ocr.onnx_ctc import OnnxCtcOcr\nfrom bdalpr.alpr.tracking import BoxDetection, track_vehicle_detections\nfrom bdalpr.alpr.recognition_logic import (
    OcrHypothesis,
    combine_temporal_observations,
    decide_recognition,
    fuse_ocr_hypotheses,
)
\nfrom bdalpr.alpr.validation import (
    BangladeshPlateValidator,
    PlateValidationStatus,
    build_official_2022_validator,
)
from bdalpr.pipeline.contracts import (
    PipelineContext,
    PipelineReport,
    StageDefinition,
    StageResult,
    StageStatus,
)

StageHandler = Callable[[StageDefinition, PipelineContext, Mapping[str, StageResult]], StageResult]

DEFAULT_STAGES: tuple[StageDefinition, ...] = (
    StageDefinition("vehicle_detection", "Vehicle Detection AI", 0),
    StageDefinition("vehicle_tracking", "Vehicle Tracking AI", 1, ("vehicle_detection",)),
    StageDefinition("plate_detection", "Plate Detection AI", 2, ("vehicle_detection",)),
    StageDefinition("plate_corner_detection", "Plate Corner Detection AI", 3, ("plate_detection",)),
    StageDefinition(
        "plate_rectification",
        "Plate Rectification",
        4,
        ("plate_detection", "plate_corner_detection"),
    ),
    StageDefinition("image_quality", "Image Quality AI", 5, ("plate_rectification",)),
    StageDefinition(
        "image_enhancement",
        "Image Enhancement AI",
        6,
        ("plate_rectification", "image_quality"),
    ),
    StageDefinition(
        "character_detection",
        "Character Detection AI",
        7,
        ("plate_rectification", "image_enhancement"),
    ),
    StageDefinition("bangla_ocr", "Bangla OCR AI", 8, ("character_detection",)),
    StageDefinition("digit_ocr", "Digit OCR AI", 9, ("character_detection",)),
    StageDefinition("ocr_fusion", "OCR Fusion AI", 10, ("bangla_ocr", "digit_ocr")),
    StageDefinition(
        "bangladesh_plate_validation",
        "Bangladesh Plate Validation AI",
        11,
        ("ocr_fusion",),
    ),
    StageDefinition(
        "temporal_recognition",
        "Temporal Recognition AI",
        12,
        ("vehicle_tracking", "bangladesh_plate_validation"),
    ),
    StageDefinition(
        "final_decision",
        "Final Decision Engine",
        13,
        ("image_quality", "bangladesh_plate_validation", "temporal_recognition"),
    ),
)


class StageRegistry:
    """Validated immutable stage catalogue with independently registered handlers."""

    def __init__(self, stages: Sequence[StageDefinition]) -> None:
        self._stages = tuple(sorted(stages, key=lambda stage: stage.index))
        self._by_key = {stage.key: stage for stage in self._stages}
        if not self._stages:
            raise ValueError("At least one stage is required.")
        if len(self._by_key) != len(self._stages):
            raise ValueError("Stage keys must be unique.")
        if len({stage.index for stage in self._stages}) != len(self._stages):
            raise ValueError("Stage indices must be unique.")
        for stage in self._stages:
            unknown = set(stage.dependencies) - self._by_key.keys()
            if unknown:
                raise ValueError(f"{stage.key} has unknown dependencies: {sorted(unknown)}")
            for dependency in stage.dependencies:
                if self._by_key[dependency].index >= stage.index:
                    raise ValueError(
                        f"{stage.key} must appear after dependency {dependency}."
                    )
        self._handlers: dict[str, StageHandler] = {}

    @property
    def stages(self) -> tuple[StageDefinition, ...]:
        return self._stages

    def register(self, stage_key: str, handler: StageHandler) -> None:
        if stage_key not in self._by_key:
            raise KeyError(f"Unknown pipeline stage: {stage_key}")
        if stage_key in self._handlers:
            raise ValueError(f"A handler is already registered for {stage_key}.")
        if not callable(handler):
            raise TypeError("Stage handler must be callable.")
        self._handlers[stage_key] = handler

    def handler_for(self, stage_key: str) -> StageHandler | None:
        return self._handlers.get(stage_key)


def create_bangladesh_plate_validation_handler(
    validator: BangladeshPlateValidator,
) -> StageHandler:
    """Create a rule-based validator handler consuming OCR Fusion structured output."""

    def handle(
        stage: StageDefinition,
        context: PipelineContext,
        previous: Mapping[str, StageResult],
    ) -> StageResult:
        fused = previous["ocr_fusion"]
        line1 = fused.data.get("line1")
        line2 = fused.data.get("line2")
        if not isinstance(line1, str) or not isinstance(line2, str):
            validation = validator.validate("", "")
        else:
            validation = validator.validate(line1, line2)

        warnings = list(validation.warnings)
        warnings.extend(f"validation_error:{item}" for item in validation.errors)
        payload: dict[str, str | int | float | bool | None] = {
            "normalized_plate": validation.normalized_plate,
            "registration_area": validation.registration_area,
            "vehicle_class": validation.vehicle_class,
            "series_ascii": validation.series_ascii,
            "serial_ascii": validation.serial_ascii,
            "validation_status": validation.status.value,
            "catalogue_version": validator.catalogue_version,
            "warnings": "; ".join(warnings),
        }
        return StageResult(
            stage_key=stage.key,
            status=(
                StageStatus.COMPLETED
                if validation.status is PlateValidationStatus.ACCEPTED
                else StageStatus.REVIEW_REQUIRED
            ),
            input_ref=fused.output_ref or context.asset_ref,
            output_ref=validation.normalized_plate,
            metrics={
                "validation_status": validation.status.value,
                "warning_count": len(validation.warnings),
                "error_count": len(validation.errors),
            },
            data=payload,
            warnings=tuple(warnings),
        )

    return handle


def build_default_registry(
    plate_validator: BangladeshPlateValidator | None = None,
) -> StageRegistry:
    registry = StageRegistry(DEFAULT_STAGES)
    registry.register(
        "bangladesh_plate_validation",
        create_bangladesh_plate_validation_handler(
            plate_validator or build_official_2022_validator()
        ),
    )
    return registry


class PipelineRunner:
    """Run registered modules in dependency order and expose honest missing stages."""

    def __init__(self, registry: StageRegistry) -> None:
        self.registry = registry

    def run(self, context: PipelineContext) -> PipelineReport:
        results: dict[str, StageResult] = {}
        for stage in self.registry.stages:
            blocked = [
                dependency
                for dependency in stage.dependencies
                if results[dependency].status is not StageStatus.COMPLETED
            ]
            if blocked:
                results[stage.key] = StageResult(
                    stage_key=stage.key,
                    status=StageStatus.SKIPPED,
                    input_ref=context.asset_ref,
                    warnings=(f"Blocked by incomplete dependencies: {', '.join(blocked)}",),
                    error_code="dependency_not_completed",
                    error_message="One or more upstream stages did not complete.",
                )
                continue

            handler = self.registry.handler_for(stage.key)
            if handler is None:
                results[stage.key] = StageResult(
                    stage_key=stage.key,
                    status=StageStatus.NOT_IMPLEMENTED,
                    input_ref=context.asset_ref,
                    error_code="not_implemented",
                    error_message="No model handler is registered for this module.",
                )
                continue

            started = perf_counter()
            try:
                result = handler(stage, context, dict(results))
                if not isinstance(result, StageResult):
                    raise TypeError("Stage handler must return StageResult.")
                if result.stage_key != stage.key:
                    raise ValueError(
                        f"Handler for {stage.key} returned result for {result.stage_key}."
                    )
                elapsed_ms = max(0, round((perf_counter() - started) * 1000))
                if result.processing_ms is None:
                    result = replace(result, processing_ms=elapsed_ms)
                results[stage.key] = result
            except Exception as exc:  # noqa: BLE001 - isolate plugin failures from the application
                results[stage.key] = StageResult(
                    stage_key=stage.key,
                    status=StageStatus.FAILED,
                    input_ref=context.asset_ref,
                    processing_ms=max(0, round((perf_counter() - started) * 1000)),
                    error_code="stage_execution_failed",
                    error_message=f"{type(exc).__name__}: {exc}"[:1000],
                )

        ordered = tuple(results[stage.key] for stage in self.registry.stages)
        if all(item.status is StageStatus.COMPLETED for item in ordered):
            overall = StageStatus.COMPLETED
        elif any(item.status is StageStatus.REVIEW_REQUIRED for item in ordered):
            overall = StageStatus.REVIEW_REQUIRED
        elif any(item.status is StageStatus.FAILED for item in ordered):
            overall = StageStatus.FAILED
        else:
            overall = StageStatus.NOT_IMPLEMENTED
        return PipelineReport(asset_ref=context.asset_ref, results=ordered, status=overall)
