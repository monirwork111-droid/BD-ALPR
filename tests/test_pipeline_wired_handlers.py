"""Integration tests for wired classical/evidence-policy pipeline handlers."""
from __future__ import annotations

import io

from PIL import Image

from bdalpr.pipeline.contracts import PipelineContext, StageStatus
from bdalpr.pipeline.registry import build_default_registry, PipelineRunner


def _png() -> bytes:
    image = Image.new("RGB", (480, 160), (100, 130, 160))
    output = io.BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def test_default_registry_registers_only_concrete_rule_and_classical_handlers():
    registry = build_default_registry()
    assert len(registry.stages) == 14
    assert registry.handler_for("image_quality") is not None
    assert registry.handler_for("image_enhancement") is not None
    assert registry.handler_for("plate_rectification") is not None
    assert registry.handler_for("ocr_fusion") is not None
    assert registry.handler_for("temporal_recognition") is not None
    assert registry.handler_for("final_decision") is not None
    assert registry.handler_for("bangladesh_plate_validation") is not None
    # Neural inference modules remain honestly unregistered until actual model adapters exist.
    assert registry.handler_for("bangla_ocr") is None
    assert registry.handler_for("digit_ocr") is None
    assert registry.handler_for("character_detection") is not None


def test_runner_never_reports_full_alpr_completion_without_model_handlers():
    report = PipelineRunner(build_default_registry()).run(
        PipelineContext("asset-001", {"image_bytes": _png()})
    )
    assert report.status is not StageStatus.COMPLETED
    assert report.not_implemented_count > 0
    assert report.by_stage["bangla_ocr"].status is StageStatus.NOT_IMPLEMENTED
    assert report.by_stage["digit_ocr"].status is StageStatus.NOT_IMPLEMENTED
    assert report.by_stage["final_decision"].status is not StageStatus.COMPLETED


def test_optional_onnx_ocr_engines_register_as_independent_stage_handlers():
    class FakeOcrEngine:
        def predict(self, crop_bytes):
            from bdalpr.alpr.ocr.onnx_ctc import OcrPrediction
            assert crop_bytes == b"crop"
            return OcrPrediction("ঢাকা", 0.88, 4, "test-model", "a" * 64)

    registry = build_default_registry(ocr_engines={
        "bangla_ocr": FakeOcrEngine(),
        "digit_ocr": FakeOcrEngine(),
    })
    assert registry.handler_for("bangla_ocr") is not None
    assert registry.handler_for("digit_ocr") is not None


def test_vehicle_tracking_handler_consumes_provided_frame_detections():
    registry = build_default_registry()
    handler = registry.handler_for("vehicle_tracking")
    from bdalpr.pipeline.contracts import StageDefinition
    stage = StageDefinition("vehicle_tracking", "Vehicle Tracking", 1)
    result = handler(stage, PipelineContext("video-001", {
        "frame_vehicle_detections": [
            [{"label": "car", "confidence": 0.9, "x": 0.1, "y": 0.1,
              "width": 0.2, "height": 0.2}],
            [{"label": "car", "confidence": 0.91, "x": 0.12, "y": 0.1,
              "width": 0.2, "height": 0.2}],
        ],
    }), {})
    assert result.status is StageStatus.COMPLETED
    assert result.metrics["unique_track_count"] == 1
    assert result.data["learned_reidentification"] is False


def test_character_detection_stage_returns_reviewable_regions_not_ai_claims():
    from bdalpr.pipeline.contracts import StageDefinition
    from PIL import Image, ImageDraw
    import io
    image = Image.new("L", (320, 100), 245)
    draw = ImageDraw.Draw(image)
    for x in (50, 100, 150):
        draw.rectangle((x, 25, x + 12, 75), fill=20)
    stream = io.BytesIO()
    image.save(stream, "PNG")
    handler = build_default_registry().handler_for("character_detection")
    result = handler(StageDefinition("character_detection", "Character Detection", 7),
                     PipelineContext("plate-001", {"plate_crop_bytes": stream.getvalue()}), {})
    assert result.status is StageStatus.COMPLETED
    assert result.metrics["region_count"] == 3
    assert result.data["learned_detector"] is False


def test_optional_plate_detector_registers_independent_plate_stage():
    from bdalpr.alpr.plate_detection_onnx import PlateDetectionReport, PlateDetection

    class FakePlateDetector:
        def predict(self, image_bytes):
            assert image_bytes == b"frame-bytes"
            return PlateDetectionReport((PlateDetection("plate", 0.9, 0.1, 0.2, 0.4, 0.1),),
                "plate-model", "v1", "a" * 64, "onnxruntime", "CPUExecutionProvider")

    registry = build_default_registry(plate_detector=FakePlateDetector())
    handler = registry.handler_for("plate_detection")
    from bdalpr.pipeline.contracts import StageDefinition
    result = handler(StageDefinition("plate_detection", "Plate Detection", 2),
        PipelineContext("asset-1", {"image_bytes": b"frame-bytes"}), {})
    assert result.status is StageStatus.COMPLETED
    assert result.data["detections"][0]["label"] == "plate"
    assert result.data["confidence_calibrated"] is False
