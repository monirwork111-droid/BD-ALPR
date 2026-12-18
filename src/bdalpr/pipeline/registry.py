"""Default 14-module registry and fail-closed pipeline orchestration."""
from __future__ import annotations

import base64
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from time import perf_counter
from typing import Any

from bdalpr.alpr.character_segmentation import propose_character_regions
from bdalpr.alpr.image_stages import assess_image_quality, enhance_plate_image, rectify_plate_image
from bdalpr.alpr.ocr.onnx_ctc import OnnxCtcOcr
from bdalpr.alpr.plate_detection_onnx import OnnxPlateDetector
from bdalpr.alpr.recognition_logic import (
    OcrHypothesis, combine_temporal_observations, decide_recognition, fuse_ocr_hypotheses,
)
from bdalpr.alpr.tracking import BoxDetection, track_vehicle_detections
from bdalpr.alpr.validation import (
    BangladeshPlateValidator, PlateValidationStatus, build_official_2022_validator,
)
from bdalpr.pipeline.contracts import (
    PipelineContext, PipelineReport, StageDefinition, StageResult, StageStatus,
)

StageHandler = Callable[[StageDefinition, PipelineContext, Mapping[str, StageResult]], StageResult]
DEFAULT_STAGES: tuple[StageDefinition, ...] = (
    StageDefinition("vehicle_detection", "Vehicle Detection AI", 0),
    StageDefinition("vehicle_tracking", "Vehicle Tracking AI", 1, ("vehicle_detection",)),
    StageDefinition("plate_detection", "Plate Detection AI", 2, ("vehicle_detection",)),
    StageDefinition("plate_corner_detection", "Plate Corner Detection AI", 3, ("plate_detection",)),
    StageDefinition("plate_rectification", "Plate Rectification", 4, ("plate_detection", "plate_corner_detection")),
    StageDefinition("image_quality", "Image Quality AI", 5, ("plate_rectification",)),
    StageDefinition("image_enhancement", "Image Enhancement AI", 6, ("plate_rectification", "image_quality")),
    StageDefinition("character_detection", "Character Detection AI", 7, ("plate_rectification", "image_enhancement")),
    StageDefinition("bangla_ocr", "Bangla OCR AI", 8, ("character_detection",)),
    StageDefinition("digit_ocr", "Digit OCR AI", 9, ("character_detection",)),
    StageDefinition("ocr_fusion", "OCR Fusion AI", 10, ("bangla_ocr", "digit_ocr")),
    StageDefinition("bangladesh_plate_validation", "Bangladesh Plate Validation AI", 11, ("ocr_fusion",)),
    StageDefinition("temporal_recognition", "Temporal Recognition AI", 12, ("vehicle_tracking", "bangladesh_plate_validation")),
    StageDefinition("final_decision", "Final Decision Engine", 13, ("image_quality", "bangladesh_plate_validation", "temporal_recognition")),
)


class StageRegistry:
    """Validated stage catalogue with independently registered handlers."""
    def __init__(self, stages: Sequence[StageDefinition]) -> None:
        self._stages = tuple(sorted(stages, key=lambda stage: stage.index))
        self._by_key = {stage.key: stage for stage in self._stages}
        if not self._stages or len(self._by_key) != len(self._stages):
            raise ValueError("Stage catalogue must be non-empty and have unique keys.")
        if len({stage.index for stage in self._stages}) != len(self._stages):
            raise ValueError("Stage indices must be unique.")
        for stage in self._stages:
            if set(stage.dependencies) - self._by_key.keys():
                raise ValueError(f"{stage.key} has unknown dependencies.")
            if any(self._by_key[key].index >= stage.index for key in stage.dependencies):
                raise ValueError(f"{stage.key} must follow all dependencies.")
        self._handlers: dict[str, StageHandler] = {}

    @property
    def stages(self) -> tuple[StageDefinition, ...]:
        return self._stages

    def register(self, stage_key: str, handler: StageHandler) -> None:
        if stage_key not in self._by_key or stage_key in self._handlers or not callable(handler):
            raise ValueError(f"Invalid or duplicate handler registration: {stage_key}")
        self._handlers[stage_key] = handler

    def handler_for(self, stage_key: str) -> StageHandler | None:
        return self._handlers.get(stage_key)


def _review_result(stage: StageDefinition, context: PipelineContext, reason: str, data: Mapping[str, Any] | None = None) -> StageResult:
    return StageResult(stage.key, StageStatus.REVIEW_REQUIRED, input_ref=context.asset_ref,
                       data=dict(data or {}), warnings=(reason,))


def _bytes_from(context: PipelineContext, key: str = "image_bytes") -> bytes:
    value = context.metadata.get(key)
    if not isinstance(value, bytes) or not value:
        raise ValueError(f"Pipeline metadata must provide non-empty {key} bytes.")
    return value


def create_vehicle_tracking_handler() -> StageHandler:
    def handle(stage, context, previous):
        raw = context.metadata.get("frame_vehicle_detections")
        if not isinstance(raw, list) or not raw:
            return _review_result(stage, context, "frame_vehicle_detections_missing")
        frames = []
        for frame in raw:
            if not isinstance(frame, list):
                raise ValueError("Each frame detection collection must be a list.")
            frames.append([BoxDetection(
                str(item["label"]), float(item["confidence"]), float(item["x"]),
                float(item["y"]), float(item["width"]), float(item["height"]),
            ) for item in frame])
        tracks = track_vehicle_detections(frames)
        return StageResult(stage.key, StageStatus.COMPLETED, input_ref=context.asset_ref,
            metrics={"observation_count": len(tracks), "unique_track_count": len({t.track_id for t in tracks})},
            data={"tracks": [{"frame": t.frame_index, "track_id": t.track_id,
                "box": t.detection.__dict__ if hasattr(t.detection, "__dict__") else {
                    "label": t.detection.label, "confidence": t.detection.confidence,
                    "x": t.detection.x, "y": t.detection.y, "width": t.detection.width, "height": t.detection.height},
                "iou": t.iou, "is_new_track": t.is_new_track} for t in tracks],
                "method": "classical_iou_tracker_v1", "learned_reidentification": False})
    return handle


def create_plate_detection_handler(detector: OnnxPlateDetector) -> StageHandler:
    def handle(stage, context, previous):
        crop_key = "vehicle_crop_bytes" if context.metadata.get("vehicle_crop_bytes") else "image_bytes"
        report = detector.predict(_bytes_from(context, crop_key))
        data = {"detections": [item.as_dict() for item in report.detections],
                "model_id": report.model_id, "model_version": report.model_version,
                "model_sha256": report.model_sha256, "runtime": report.runtime,
                "provider": report.provider, "confidence_calibrated": report.confidence_calibrated,
                "method": report.method}
        if not report.detections:
            return _review_result(stage, context, "no_plate_detections", data)
        return StageResult(stage.key, StageStatus.COMPLETED, input_ref=context.asset_ref,
            confidence=max(item.confidence for item in report.detections), model_version=report.model_version,
            metrics={"detection_count": len(report.detections)}, data=data)
    return handle


def create_image_quality_handler() -> StageHandler:
    def handle(stage, context, previous):
        report = assess_image_quality(_bytes_from(context, "plate_crop_bytes"))
        return StageResult(stage.key, StageStatus.REVIEW_REQUIRED if not report.usable else StageStatus.COMPLETED,
            input_ref=context.asset_ref, quality=report.quality_score, metrics={
                "width": report.width, "height": report.height, "quality_score": report.quality_score,
                "issue_count": len(report.issues)}, data=report.as_dict(),
            warnings=report.issues)
    return handle


def create_image_enhancement_handler() -> StageHandler:
    def handle(stage, context, previous):
        source = _bytes_from(context, "plate_crop_bytes")
        derivative = enhance_plate_image(source)
        return StageResult(stage.key, StageStatus.COMPLETED, input_ref=context.asset_ref,
            output_ref=derivative.output_sha256, data={**derivative.as_dict(),
            "enhanced_png_base64": base64.b64encode(derivative.image_bytes).decode("ascii")})
    return handle


def create_plate_rectification_handler() -> StageHandler:
    def handle(stage, context, previous):
        corners = context.metadata.get("plate_corners")
        if not isinstance(corners, (list, tuple)):
            return _review_result(stage, context, "plate_corners_missing")
        derivative = rectify_plate_image(_bytes_from(context, "plate_crop_bytes"), corners)
        return StageResult(stage.key, StageStatus.COMPLETED, input_ref=context.asset_ref,
            output_ref=derivative.output_sha256, data={**derivative.as_dict(),
            "rectified_png_base64": base64.b64encode(derivative.image_bytes).decode("ascii")})
    return handle


def create_character_detection_handler() -> StageHandler:
    def handle(stage, context, previous):
        report = propose_character_regions(_bytes_from(context, "plate_crop_bytes"))
        data = {"regions": [{**region.as_dict(), "crop_png_base64": base64.b64encode(region.crop_png).decode("ascii")}
                            for region in report.regions],
                "image_width": report.image_width, "image_height": report.image_height,
                "threshold": report.threshold, "method": report.method, "learned_detector": False}
        return StageResult(stage.key, StageStatus.REVIEW_REQUIRED if not report.regions else StageStatus.COMPLETED,
            input_ref=context.asset_ref, metrics={"region_count": len(report.regions)},
            data=data, warnings=(report.status,) if not report.regions else ())
    return handle


def create_ocr_handler(engine: OnnxCtcOcr, module_key: str) -> StageHandler:
    def handle(stage, context, previous):
        prediction = engine.predict(_bytes_from(context, "plate_crop_bytes"))
        return StageResult(stage.key, StageStatus.REVIEW_REQUIRED if not prediction.text else StageStatus.COMPLETED,
            input_ref=context.asset_ref, output_ref=prediction.text, confidence=prediction.confidence,
            model_version=prediction.model_version, metrics={"token_count": prediction.token_count},
            data={**prediction.as_dict(), "confidence_calibrated": False, "module": module_key})
    return handle


def create_ocr_fusion_handler() -> StageHandler:
    def handle(stage, context, previous):
        hypotheses = []
        for key in ("bangla_ocr", "digit_ocr"):
            result = previous[key]
            text = result.data.get("text")
            if isinstance(text, str) and text:
                hypotheses.append(OcrHypothesis(text, result.confidence or 0.0, key))
        fusion = fuse_ocr_hypotheses(hypotheses)
        data = fusion.as_dict()
        data["line1"] = fusion.selected_text or ""
        data["line2"] = ""
        return StageResult(stage.key, StageStatus.REVIEW_REQUIRED if fusion.review_required else StageStatus.COMPLETED,
            input_ref=context.asset_ref, output_ref=fusion.selected_text,
            confidence=max((h.confidence for h in hypotheses), default=None),
            metrics={"candidate_count": len(fusion.candidates), "agreement": fusion.agreement},
            data=data, warnings=(fusion.reason,) if fusion.review_required else ())
    return handle


def create_bangladesh_plate_validation_handler(validator: BangladeshPlateValidator) -> StageHandler:
    def handle(stage, context, previous):
        fused = previous["ocr_fusion"]
        line1, line2 = fused.data.get("line1"), fused.data.get("line2")
        validation = validator.validate(line1 if isinstance(line1, str) else "",
                                        line2 if isinstance(line2, str) else "")
        warnings = tuple(validation.warnings) + tuple(f"validation_error:{item}" for item in validation.errors)
        data = {"normalized_plate": validation.normalized_plate, "registration_area": validation.registration_area,
            "vehicle_class": validation.vehicle_class, "series_ascii": validation.series_ascii,
            "serial_ascii": validation.serial_ascii, "validation_status": validation.status.value,
            "catalogue_version": validator.catalogue_version, "warnings": list(warnings)}
        return StageResult(stage.key, StageStatus.COMPLETED if validation.status is PlateValidationStatus.ACCEPTED
            else StageStatus.REVIEW_REQUIRED, input_ref=fused.output_ref or context.asset_ref,
            output_ref=validation.normalized_plate, metrics={"validation_status": validation.status.value},
            data=data, warnings=warnings)
    return handle


def create_temporal_handler() -> StageHandler:
    def handle(stage, context, previous):
        raw = context.metadata.get("temporal_ocr_observations")
        if raw is None:
            return StageResult(stage.key, StageStatus.SKIPPED, input_ref=context.asset_ref,
                data={"applicable": False, "reason": "single_image_or_no_track_observations"})
        hypotheses = [OcrHypothesis(str(item["text"]), float(item["confidence"]),
            str(item.get("source_module", "ocr_full_plate")), str(item.get("frame_ref", "")) or None)
            for item in raw]
        consensus = combine_temporal_observations(hypotheses)
        return StageResult(stage.key, StageStatus.REVIEW_REQUIRED if consensus.review_required else StageStatus.COMPLETED,
            input_ref=context.asset_ref, output_ref=consensus.selected_text,
            confidence=consensus.agreement, metrics={"observations": consensus.observations,
                "supporting_observations": consensus.supporting_observations, "agreement": consensus.agreement},
            data={"selected_text": consensus.selected_text, "review_required": consensus.review_required,
                "reason": consensus.reason}, warnings=(consensus.reason,) if consensus.review_required else ())
    return handle


def create_final_decision_handler() -> StageHandler:
    def handle(stage, context, previous):
        fused = previous["ocr_fusion"]
        validation = previous["bangladesh_plate_validation"]
        quality = previous["image_quality"]
        temporal = previous["temporal_recognition"]
        decision = decide_recognition(
            plate_text=fused.data.get("selected_text"),
            confidence=fused.confidence, quality=quality.quality,
            validation_status=str(validation.data.get("validation_status", "unknown")),
            upstream_statuses=[previous[key].status.value for key in (
                "vehicle_detection", "vehicle_tracking", "plate_detection", "plate_corner_detection",
                "plate_rectification", "image_quality", "image_enhancement", "character_detection",
                "bangla_ocr", "digit_ocr", "ocr_fusion", "bangladesh_plate_validation", "temporal_recognition")],
            review_required=any(previous[key].status is StageStatus.REVIEW_REQUIRED for key in previous),
            acceptance_threshold=float(context.metadata.get("acceptance_threshold", 0.95)),
            minimum_quality=float(context.metadata.get("minimum_quality", 0.70)),
            policy_version=str(context.metadata.get("decision_policy_version", "conservative-v1")))
        return StageResult(stage.key, StageStatus.REVIEW_REQUIRED if decision.status.value == "need_review"
            else StageStatus.COMPLETED, input_ref=context.asset_ref, output_ref=decision.plate_text,
            confidence=decision.confidence, metrics={"decision_status": decision.status.value},
            data={"status": decision.status.value, "plate_text": decision.plate_text,
                "reasons": list(decision.reasons), "policy_version": decision.policy_version})
    return handle


def build_default_registry(
    plate_validator: BangladeshPlateValidator | None = None,
    *,
    plate_detector: OnnxPlateDetector | None = None,
    ocr_engines: Mapping[str, OnnxCtcOcr] | None = None,
) -> StageRegistry:
    registry = StageRegistry(DEFAULT_STAGES)
    registry.register("vehicle_tracking", create_vehicle_tracking_handler())
    registry.register("plate_rectification", create_plate_rectification_handler())
    registry.register("image_quality", create_image_quality_handler())
    registry.register("image_enhancement", create_image_enhancement_handler())
    registry.register("character_detection", create_character_detection_handler())
    registry.register("ocr_fusion", create_ocr_fusion_handler())
    registry.register("bangladesh_plate_validation",
        create_bangladesh_plate_validation_handler(plate_validator or build_official_2022_validator()))
    registry.register("temporal_recognition", create_temporal_handler())
    registry.register("final_decision", create_final_decision_handler())
    if plate_detector is not None:
        registry.register("plate_detection", create_plate_detection_handler(plate_detector))
    for key, engine in (ocr_engines or {}).items():
        if key not in {"bangla_ocr", "digit_ocr"}:
            raise ValueError(f"Unsupported OCR stage: {key}")
        registry.register(key, create_ocr_handler(engine, key))
    return registry


class PipelineRunner:
    """Run registered modules in dependency order and expose honest missing stages."""
    def __init__(self, registry: StageRegistry) -> None:
        self.registry = registry

    def run(self, context: PipelineContext) -> PipelineReport:
        results: dict[str, StageResult] = {}
        for stage in self.registry.stages:
            blocked = [dependency for dependency in stage.dependencies
                       if results[dependency].status is not StageStatus.COMPLETED]
            if blocked:
                results[stage.key] = StageResult(stage.key, StageStatus.SKIPPED,
                    input_ref=context.asset_ref, warnings=(f"Blocked by incomplete dependencies: {', '.join(blocked)}",),
                    error_code="dependency_not_completed", error_message="One or more upstream stages did not complete.")
                continue
            handler = self.registry.handler_for(stage.key)
            if handler is None:
                results[stage.key] = StageResult(stage.key, StageStatus.NOT_IMPLEMENTED,
                    input_ref=context.asset_ref, error_code="not_implemented",
                    error_message="No model handler is registered for this module.")
                continue
            started = perf_counter()
            try:
                result = handler(stage, context, dict(results))
                if not isinstance(result, StageResult) or result.stage_key != stage.key:
                    raise TypeError(f"Handler for {stage.key} returned an invalid StageResult.")
                if result.processing_ms is None:
                    result = replace(result, processing_ms=max(0, round((perf_counter() - started) * 1000)))
                results[stage.key] = result
            except Exception as exc:  # noqa: BLE001 - isolate module failures
                results[stage.key] = StageResult(stage.key, StageStatus.FAILED, input_ref=context.asset_ref,
                    processing_ms=max(0, round((perf_counter() - started) * 1000)),
                    error_code="stage_execution_failed", error_message=f"{type(exc).__name__}: {exc}"[:1000])
        ordered = tuple(results[stage.key] for stage in self.registry.stages)
        if all(item.status is StageStatus.COMPLETED for item in ordered):
            overall = StageStatus.COMPLETED
        elif any(item.status is StageStatus.REVIEW_REQUIRED for item in ordered):
            overall = StageStatus.REVIEW_REQUIRED
        elif any(item.status is StageStatus.FAILED for item in ordered):
            overall = StageStatus.FAILED
        else:
            overall = StageStatus.NOT_IMPLEMENTED
        return PipelineReport(context.asset_ref, ordered, overall)
