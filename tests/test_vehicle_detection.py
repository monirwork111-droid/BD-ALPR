"""Tests for verified Vehicle Detection model boundaries and inference output."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from bdalpr.alpr.detection import (
    VehicleDetectionError,
    VehicleDetectionService,
    resolve_inference_device,
)
from bdalpr.hub.manifest import ModelPackageManifest, PackageFormat
from bdalpr.pipeline import StageStatus


class StubPredictor:
    """Test double only; it is not a production vehicle detection model."""

    def __init__(self, result):
        self.result = result
        self.device = None
        self.loaded_path = None
        self.loaded_manifest = None

    def load(
        self,
        weights_path: Path,
        *,
        manifest: ModelPackageManifest,
        requested_device: str,
    ) -> None:
        self.loaded_path = weights_path
        self.loaded_manifest = manifest
        self.requested_device = requested_device

    def predict(self, image_bytes: bytes, *, device: str):
        self.device = device
        return self.result


def _manifest(weights: bytes) -> ModelPackageManifest:
    return ModelPackageManifest(
        package_id="bd-vehicle-detector",
        version="0.1.0-test",
        format=PackageFormat.ONNX,
        architecture="yolo",
        runtime="onnxruntime",
        weights_path="vehicle.onnx",
        weights_sha256=hashlib.sha256(weights).hexdigest(),
        license_id="test-only-not-for-distribution",
        input_schema={"media_type": "image/*"},
        output_schema={
            "task": "object_detection",
            "coordinate_space": "normalized",
            "labels": ["car", "bus", "truck", "motorcycle"],
        },
        preprocessing={"color": "RGB"},
    )


def _service(tmp_path: Path, predictor: StubPredictor, *, weights=b"test-model"):
    (tmp_path / "vehicle.onnx").write_bytes(weights)
    return VehicleDetectionService(
        manifest=_manifest(weights),
        weights_root=tmp_path,
        predictor=predictor,
        requested_device="cuda",
        available_devices=(),
    )


def test_device_selection_falls_back_to_cpu_when_cuda_is_unavailable():
    decision = resolve_inference_device("cuda", ())
    assert decision.selected == "cpu"
    assert decision.fallback_reason


def test_device_selection_uses_cuda_only_when_runtime_is_reported_available():
    assert resolve_inference_device("auto", ("cpu", "cuda")).selected == "cuda"
    assert resolve_inference_device("cpu", ("cuda",)).selected == "cpu"


def test_vehicle_detection_returns_verified_stage_visualization(tmp_path):
    predictor = StubPredictor(
        [{"label": "car", "confidence": 0.91, "x": 0.1, "y": 0.2, "width": 0.3, "height": 0.25}]
    )
    service = _service(tmp_path, predictor)
    image = b"registered-image-bytes"
    result = service.detect(
        image,
        image_asset_id=str(uuid4()),
        image_sha256=hashlib.sha256(image).hexdigest(),
    )
    assert result.status is StageStatus.COMPLETED
    assert result.stage_key == "vehicle_detection"
    assert result.model_version == "0.1.0-test"
    assert result.data["detections"][0]["label"] == "car"
    assert result.data["visualization"]["image_sha256"] == hashlib.sha256(image).hexdigest()
    assert predictor.device == "cpu"
    assert predictor.loaded_path == tmp_path / "vehicle.onnx"
    assert predictor.loaded_manifest is service.manifest
    assert result.metrics["gpu_fallback"]


def test_empty_detection_is_review_required_not_fake_success(tmp_path):
    service = _service(tmp_path, StubPredictor([]))
    image = b"image"
    result = service.detect(
        image,
        image_asset_id=str(uuid4()),
        image_sha256=hashlib.sha256(image).hexdigest(),
    )
    assert result.status is StageStatus.REVIEW_REQUIRED
    assert result.confidence == 0.0
    assert "No vehicle detections" in result.warnings[0]


def test_model_weights_hash_mismatch_is_rejected(tmp_path):
    (tmp_path / "vehicle.onnx").write_bytes(b"tampered")
    with pytest.raises(VehicleDetectionError, match="SHA-256"):
        VehicleDetectionService(
            manifest=_manifest(b"expected"),
            weights_root=tmp_path,
            predictor=StubPredictor([]),
        )


def test_model_weights_path_escape_is_rejected(tmp_path):
    outside = tmp_path.parent / "outside.onnx"
    outside.write_bytes(b"weights")
    root = tmp_path / "models"
    root.mkdir()
    manifest = _manifest(b"weights")
    unsafe = replace(manifest, weights_path="../outside.onnx")
    with pytest.raises(VehicleDetectionError, match="path"):
        VehicleDetectionService(
            manifest=unsafe,
            weights_root=root,
            predictor=StubPredictor([]),
        )


@pytest.mark.parametrize(
    "prediction",
    [
        {"label": "unknown", "confidence": 0.9, "x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2},
        {"label": "car", "confidence": 0.9, "x": 0.9, "y": 0.1, "width": 0.2, "height": 0.2},
        {"label": "car", "confidence": float("nan"), "x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2},
    ],
)
def test_invalid_model_predictions_are_rejected(tmp_path, prediction):
    service = _service(tmp_path, StubPredictor([prediction]))
    image = b"image"
    with pytest.raises(VehicleDetectionError):
        service.detect(
            image,
            image_asset_id=str(uuid4()),
            image_sha256=hashlib.sha256(image).hexdigest(),
        )


def test_registered_image_hash_must_match_before_inference(tmp_path):
    predictor = StubPredictor([])
    service = _service(tmp_path, predictor)
    with pytest.raises(VehicleDetectionError, match="Image SHA-256"):
        service.detect(b"image", image_asset_id=str(uuid4()), image_sha256="0" * 64)
    assert predictor.device is None
