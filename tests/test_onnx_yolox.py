"""Tests for the real ONNX Runtime YOLOX adapter using a deterministic fake runtime."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import numpy as np
import pytest
from PIL import Image

from bdalpr.alpr.detection.onnx_yolox import OnnxRuntimeYoloXPredictor
from bdalpr.alpr.detection.vehicle_detection import (
    VehicleDetectionError,
    VehicleDetectionService,
)
from bdalpr.pipeline import StageStatus
from bdalpr.hub.manifest import ModelPackageManifest, PackageFormat


class FakeNode:
    def __init__(self, name, *, tensor_type="tensor(float)", shape=None):
        self.name = name
        self.type = tensor_type
        self.shape = shape


class FakeSessionOptions:
    def __init__(self):
        self.intra_op_num_threads = 0
        self.inter_op_num_threads = 0
        self.log_severity_level = 0


class FakeSession:
    def __init__(self, output, providers, *, fail_init=False, fail_run=False):
        if fail_init:
            raise RuntimeError("CUDA initialization failed")
        self.output = output
        self.providers = providers
        self.fail_run = fail_run
        self.last_tensor = None

    def get_inputs(self):
        return [FakeNode("images", shape=[1, 3, 64, 64])]

    def get_outputs(self):
        return [FakeNode("predictions", shape=list(self.output.shape))]

    def run(self, output_names, feed):
        if self.fail_run:
            raise RuntimeError("CUDA execution failed")
        self.last_tensor = feed["images"]
        assert output_names == ["predictions"]
        return [self.output]


class FakeOrt:
    SessionOptions = FakeSessionOptions

    def __init__(
        self,
        output,
        *,
        available=("CPUExecutionProvider",),
        fail_cuda_init=False,
        fail_cuda_run=False,
    ):
        self.output = output
        self.available = list(available)
        self.fail_cuda_init = fail_cuda_init
        self.fail_cuda_run = fail_cuda_run
        self.sessions = []

    def get_available_providers(self):
        return self.available

    def InferenceSession(self, path, *, sess_options, providers):
        session = FakeSession(
            self.output,
            providers,
            fail_init="CUDAExecutionProvider" in providers and self.fail_cuda_init,
            fail_run="CUDAExecutionProvider" in providers and self.fail_cuda_run,
        )
        self.sessions.append(session)
        return session


def _manifest() -> ModelPackageManifest:
    return ModelPackageManifest(
        package_id="bd-vehicle-yolox",
        version="1.0.0-test",
        format=PackageFormat.ONNX,
        architecture="yolox",
        runtime="onnxruntime",
        weights_path="vehicle.onnx",
        weights_sha256="a" * 64,
        license_id="test-only",
        input_schema={
            "width": 64,
            "height": 64,
            "layout": "NCHW",
            "dtype": "float32",
            "color": "RGB",
            "tensor_name": "images",
        },
        output_schema={
            "task": "object_detection",
            "coordinate_space": "normalized",
            "tensor_format": "yolox_decoded",
            "tensor_coordinate_space": "letterboxed_pixels",
            "tensor_name": "predictions",
            "labels": ["car", "bus", "truck", "motorcycle"],
        },
        preprocessing={
            "normalization": "zero_to_one",
            "resize": "letterbox",
            "letterbox_value": 114,
        },
    )


def _output():
    # [cx, cy, width, height, objectness, car, bus, truck, motorcycle]
    return np.asarray(
        [[
            [32, 32, 20, 20, 0.9, 0.9, 0.1, 0.1, 0.1],
            [32.5, 32, 20, 20, 0.8, 0.9, 0.1, 0.1, 0.1],
            [10, 10, 8, 8, 0.95, 0.1, 0.8, 0.1, 0.1],
        ]],
        dtype=np.float32,
    )


def _png(width=32, height=16):
    stream = BytesIO()
    Image.new("RGB", (width, height), (255, 0, 0)).save(stream, format="PNG")
    return stream.getvalue()


def _load_predictor(ort, *, requested_device="cpu", **kwargs):
    predictor = OnnxRuntimeYoloXPredictor(ort_module=ort, **kwargs)
    predictor.load(
        Path("verified-weights.onnx"),
        manifest=_manifest(),
        requested_device=requested_device,
    )
    return predictor


def test_cpu_inference_preprocesses_image_decodes_boxes_and_applies_classwise_nms():
    ort = FakeOrt(_output())
    predictor = _load_predictor(ort)
    detections = predictor.predict(_png(), device="cpu")

    assert len(detections) == 2
    assert detections[0]["label"] == "car"
    assert detections[0]["confidence"] == pytest.approx(0.81)
    assert detections[1]["label"] == "bus"
    assert detections[1]["confidence"] == pytest.approx(0.76)
    assert detections[0]["x"] == pytest.approx(11 / 32)
    assert detections[0]["y"] == pytest.approx(3 / 16)
    assert detections[0]["width"] == pytest.approx(10 / 32)
    tensor = ort.sessions[0].last_tensor
    assert tensor.shape == (1, 3, 64, 64)
    assert tensor.dtype == np.float32
    assert tensor.min() >= 0.0 and tensor.max() <= 1.0


def test_cuda_initialization_failure_falls_back_to_cpu_with_reason():
    ort = FakeOrt(
        _output(),
        available=("CUDAExecutionProvider", "CPUExecutionProvider"),
        fail_cuda_init=True,
    )
    predictor = _load_predictor(ort, requested_device="cuda")
    assert predictor.selected_device == "cpu"
    assert "initialization failed" in predictor.fallback_reason
    assert ort.sessions[-1].providers == ["CPUExecutionProvider"]


def test_cuda_execution_failure_recreates_cpu_session_and_retries():
    ort = FakeOrt(
        _output(),
        available=("CUDAExecutionProvider", "CPUExecutionProvider"),
        fail_cuda_run=True,
    )
    predictor = _load_predictor(ort, requested_device="cuda")
    detections = predictor.predict(_png(), device="cuda")
    assert len(detections) == 2
    assert predictor.selected_device == "cpu"
    assert "retried on CPU" in predictor.fallback_reason
    assert len(ort.sessions) == 2


def test_invalid_image_bytes_are_rejected():
    predictor = _load_predictor(FakeOrt(_output()))
    with pytest.raises(VehicleDetectionError, match="decodable image"):
        predictor.predict(b"not-an-image", device="cpu")


def test_oversized_decoded_image_is_rejected_before_tensor_creation():
    predictor = _load_predictor(FakeOrt(_output()), maximum_image_pixels=100)
    with pytest.raises(VehicleDetectionError, match="pixel limit"):
        predictor.predict(_png(32, 16), device="cpu")


def test_wrong_output_shape_is_rejected():
    ort = FakeOrt(np.zeros((1, 10, 8), dtype=np.float32))
    predictor = _load_predictor(ort)
    with pytest.raises(VehicleDetectionError, match="YOLOX output"):
        predictor.predict(_png(), device="cpu")


def test_non_finite_model_output_is_rejected():
    output = _output()
    output[0, 0, 4] = np.nan
    predictor = _load_predictor(FakeOrt(output))
    with pytest.raises(VehicleDetectionError, match="NaN or infinite"):
        predictor.predict(_png(), device="cpu")


def test_model_input_schema_must_declare_supported_preprocessing():
    manifest = _manifest()
    invalid = ModelPackageManifest(
        **{
            field: getattr(manifest, field)
            for field in manifest.__dataclass_fields__
            if field != "input_schema"
        },
        input_schema={"width": 64, "height": 64, "layout": "NHWC", "dtype": "float32"},
    )
    predictor = OnnxRuntimeYoloXPredictor(ort_module=FakeOrt(_output()))
    with pytest.raises(VehicleDetectionError, match="NCHW"):
        predictor.load(Path("model.onnx"), manifest=invalid, requested_device="cpu")



def test_verified_onnx_predictor_integrates_with_vehicle_detection_stage(tmp_path):
    weights = b"verified-test-onnx"
    weights_path = tmp_path / "vehicle.onnx"
    weights_path.write_bytes(weights)
    manifest = replace(
        _manifest(),
        weights_sha256=hashlib.sha256(weights).hexdigest(),
    )
    ort = FakeOrt(_output())
    predictor = OnnxRuntimeYoloXPredictor(ort_module=ort)
    service = VehicleDetectionService(
        manifest=manifest,
        weights_root=tmp_path,
        predictor=predictor,
        requested_device="cpu",
        available_devices=("cpu",),
    )
    image = _png()
    result = service.detect(
        image,
        image_asset_id=str(uuid4()),
        image_sha256=hashlib.sha256(image).hexdigest(),
    )
    assert result.status is StageStatus.COMPLETED
    assert result.stage_key == "vehicle_detection"
    assert result.model_version == manifest.version
    assert result.metrics["detection_count"] == 2
    assert result.metrics["device"] == "cpu"
    assert result.data["detections"][0]["label"] == "car"
    assert result.data["visualization"]["image_sha256"] == hashlib.sha256(image).hexdigest()


def test_vehicle_detection_stage_records_runtime_cpu_fallback(tmp_path):
    weights = b"verified-test-onnx"
    (tmp_path / "vehicle.onnx").write_bytes(weights)
    manifest = replace(
        _manifest(),
        weights_sha256=hashlib.sha256(weights).hexdigest(),
    )
    ort = FakeOrt(
        _output(),
        available=("CUDAExecutionProvider", "CPUExecutionProvider"),
        fail_cuda_run=True,
    )
    predictor = OnnxRuntimeYoloXPredictor(ort_module=ort)
    service = VehicleDetectionService(
        manifest=manifest,
        weights_root=tmp_path,
        predictor=predictor,
        requested_device="cuda",
        available_devices=("cpu", "cuda"),
    )
    image = _png()
    result = service.detect(
        image,
        image_asset_id=str(uuid4()),
        image_sha256=hashlib.sha256(image).hexdigest(),
    )
    assert result.status is StageStatus.COMPLETED
    assert result.metrics["device"] == "cpu"
    assert "retried on CPU" in result.metrics["gpu_fallback"]


def test_runtime_provider_selection_overrides_missing_external_device_hint(tmp_path):
    weights = b"verified-test-onnx"
    (tmp_path / "vehicle.onnx").write_bytes(weights)
    manifest = replace(
        _manifest(),
        weights_sha256=hashlib.sha256(weights).hexdigest(),
    )
    ort = FakeOrt(
        _output(),
        available=("CUDAExecutionProvider", "CPUExecutionProvider"),
    )
    predictor = OnnxRuntimeYoloXPredictor(ort_module=ort)
    service = VehicleDetectionService(
        manifest=manifest,
        weights_root=tmp_path,
        predictor=predictor,
        requested_device="auto",
    )
    image = _png()
    result = service.detect(
        image,
        image_asset_id=str(uuid4()),
        image_sha256=hashlib.sha256(image).hexdigest(),
    )
    assert result.metrics["device"] == "cuda"
    assert result.metrics["gpu_fallback"] == ""


def test_onnx_input_dimensions_must_match_manifest():
    class WrongShapeSession(FakeSession):
        def get_inputs(self):
            return [FakeNode("images", shape=[1, 3, 32, 32])]

    class WrongShapeOrt(FakeOrt):
        def InferenceSession(self, path, *, sess_options, providers):
            session = WrongShapeSession(self.output, providers)
            self.sessions.append(session)
            return session

    predictor = OnnxRuntimeYoloXPredictor(ort_module=WrongShapeOrt(_output()))
    with pytest.raises(VehicleDetectionError, match="dimension"):
        predictor.load(
            Path("model.onnx"),
            manifest=_manifest(),
            requested_device="cpu",
        )


def test_onnx_input_tensor_must_be_float32():
    class WrongTypeSession(FakeSession):
        def get_inputs(self):
            return [FakeNode("images", tensor_type="tensor(float16)", shape=[1, 3, 64, 64])]

    class WrongTypeOrt(FakeOrt):
        def InferenceSession(self, path, *, sess_options, providers):
            session = WrongTypeSession(self.output, providers)
            self.sessions.append(session)
            return session

    predictor = OnnxRuntimeYoloXPredictor(ort_module=WrongTypeOrt(_output()))
    with pytest.raises(VehicleDetectionError, match="float32"):
        predictor.load(
            Path("model.onnx"),
            manifest=_manifest(),
            requested_device="cpu",
        )


def test_global_detection_limit_does_not_starve_later_classes():
    rows = []
    for index in range(501):
        center_x = 2.0 + (index % 25) * 2.4
        center_y = 18.0 + (index // 25) * 2.1
        rows.append([center_x, center_y, 1.0, 1.0, 0.9, 0.9, 0.05, 0.05, 0.05])
    rows.append([32.0, 32.0, 4.0, 4.0, 0.99, 0.01, 0.99, 0.01, 0.01])
    output = np.asarray([rows], dtype=np.float32)
    predictor = _load_predictor(FakeOrt(output))
    detections = predictor.predict(_png(), device="cpu")
    assert len(detections) == 500
    assert detections[0]["label"] == "bus"
    assert any(item["label"] == "bus" for item in detections)
