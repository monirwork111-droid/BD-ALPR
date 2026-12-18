"""Tests for manifest-driven ONNX plate detection adapter."""
from __future__ import annotations

import io

import numpy as np
import pytest
from PIL import Image

from bdalpr.alpr.plate_detection_onnx import (
    OnnxPlateDetector, PlateDetectorConfig, PlateDetectorError,
)


class FakeSession:
    def __init__(self, output, **kwargs):
        self.output = output
        self.kwargs = kwargs

    def get_providers(self):
        return ["CPUExecutionProvider"]

    def run(self, names, inputs):
        assert names == ["predictions"]
        assert "images" in inputs
        assert inputs["images"].shape == (1, 3, 64, 128)
        return [self.output]


def _png():
    image = Image.new("RGB", (256, 128), "white")
    output = io.BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def _model(tmp_path):
    path = tmp_path / "model.onnx"
    path.write_bytes(b"test model bytes")
    return path


def _config(**overrides):
    values = dict(input_width=128, input_height=64, input_name="images",
                  output_name="predictions", labels=("plate",), score_threshold=0.3)
    values.update(overrides)
    return PlateDetectorConfig(**values)


def test_plate_detector_decodes_normalized_box_and_provenance(tmp_path):
    output = np.asarray([[64, 32, 48, 20, 0.9, 0]], dtype=np.float32)
    detector = OnnxPlateDetector(_model(tmp_path), _config(),
                                 session_factory=lambda *args, **kwargs: FakeSession(output))
    result = detector.predict(_png())
    assert len(result.detections) == 1
    box = result.detections[0]
    assert box.label == "plate"
    assert box.confidence == pytest.approx(0.9)
    assert box.x == pytest.approx(0.3125)
    assert box.y == pytest.approx(0.34375)
    assert box.width == pytest.approx(0.375)
    assert result.model_sha256
    assert result.confidence_calibrated is False


def test_plate_detector_applies_classwise_nms_and_score_threshold(tmp_path):
    output = np.asarray([
        [64, 32, 48, 20, 0.95, 0], [65, 32, 48, 20, 0.80, 0],
        [10, 10, 10, 10, 0.1, 0],
    ], dtype=np.float32)
    detector = OnnxPlateDetector(_model(tmp_path), _config(),
                                 session_factory=lambda *args, **kwargs: FakeSession(output))
    assert len(detector.predict(_png()).detections) == 1


def test_plate_detector_rejects_nan_tensor(tmp_path):
    output = np.asarray([[64, 32, 48, 20, float("nan"), 0]], dtype=np.float32)
    detector = OnnxPlateDetector(_model(tmp_path), _config(),
                                 session_factory=lambda *args, **kwargs: FakeSession(output))
    with pytest.raises(PlateDetectorError, match="NaN"):
        detector.predict(_png())


def test_plate_detector_rejects_bad_manifest_and_missing_model(tmp_path):
    with pytest.raises(PlateDetectorError):
        _config(input_width=8)
    with pytest.raises(PlateDetectorError):
        OnnxPlateDetector(tmp_path / "missing.onnx", _config(),
                           session_factory=lambda *args, **kwargs: FakeSession([]))


def test_plate_detector_rejects_oversized_or_invalid_image(tmp_path):
    detector = OnnxPlateDetector(_model(tmp_path), _config(max_image_bytes=8),
                                 session_factory=lambda *args, **kwargs: FakeSession([]))
    with pytest.raises(PlateDetectorError, match="byte limit"):
        detector.predict(_png())
