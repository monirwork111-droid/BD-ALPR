"""Verified artifact boundary and inference contract for Vehicle Detection AI.

No model framework is imported here. A separately packaged, license-reviewed
predictor must implement the protocol before this service can perform inference.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import UUID

from bdalpr.hub.manifest import ModelPackageManifest, validate_model_compatibility
from bdalpr.pipeline.contracts import StageResult, StageStatus
from bdalpr.pipeline.visualization import StageVisualization


class VehicleDetectionError(ValueError):
    """Raised when a model artifact, input or prediction violates the contract."""


@dataclass(frozen=True, slots=True)
class DeviceDecision:
    requested: str
    selected: str
    fallback_reason: str | None = None


def resolve_inference_device(
    requested: str, available_devices: Sequence[str]
) -> DeviceDecision:
    """Resolve auto/cuda/cpu without assuming that a discovered GPU is usable."""
    allowed = {"auto", "cpu", "cuda"}
    if requested not in allowed:
        raise ValueError("requested device must be 'auto', 'cpu' or 'cuda'.")
    available = set(available_devices)
    if requested == "cpu":
        return DeviceDecision(requested, "cpu")
    if requested == "cuda":
        if "cuda" in available:
            return DeviceDecision(requested, "cuda")
        return DeviceDecision(requested, "cpu", "CUDA unavailable; safe CPU fallback selected.")
    if "cuda" in available:
        return DeviceDecision(requested, "cuda")
    return DeviceDecision(requested, "cpu", "No supported GPU runtime detected; CPU selected.")


@dataclass(frozen=True, slots=True)
class VehicleDetection:
    label: str
    confidence: float
    x: float
    y: float
    width: float
    height: float

    def as_dict(self) -> dict[str, str | float]:
        return {
            "label": self.label,
            "confidence": self.confidence,
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
        }


class VehiclePredictor(Protocol):
    """Adapter implemented by a concrete, separately licensed model backend."""

    def load(
        self,
        weights_path: Path,
        *,
        manifest: ModelPackageManifest,
        requested_device: str,
    ) -> None:
        """Load exactly the verified artifact supplied by the service."""

    def predict(
        self, image_bytes: bytes, *, device: str
    ) -> Sequence[Mapping[str, object]]:
        """Return normalized xywh boxes with label and confidence."""


def verify_model_weights(
    manifest: ModelPackageManifest,
    weights_root: Path,
    *,
    supported_runtimes: Sequence[str],
    supported_architectures: Sequence[str],
    maximum_bytes: int = 8 * 1024 * 1024 * 1024,
) -> Path:
    """Verify manifest compatibility, safe containment, regular file and SHA-256."""
    issues = validate_model_compatibility(
        manifest,
        supported_runtimes=supported_runtimes,
        supported_architectures=supported_architectures,
    )
    if issues:
        raise VehicleDetectionError(
            "Model manifest is invalid: " + "; ".join(f"{item.field}:{item.code}" for item in issues)
        )
    if maximum_bytes <= 0:
        raise ValueError("maximum_bytes must be positive.")

    root = weights_root.resolve(strict=True)
    candidate = root.joinpath(*Path(manifest.weights_path).parts)
    current = root
    for part in Path(manifest.weights_path).parts:
        current = current / part
        if current.is_symlink():
            raise VehicleDetectionError("Symbolic links are not allowed in model weight paths.")
    try:
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError) as exc:
        raise VehicleDetectionError("Model weights path escapes the configured model root or is missing.") from exc
    if not resolved.is_file() or resolved.is_symlink():
        raise VehicleDetectionError("Model weights must be a regular file, not a symlink.")
    size = resolved.stat().st_size
    if size <= 0 or size > maximum_bytes:
        raise VehicleDetectionError("Model weights size is empty or exceeds the configured limit.")

    digest = hashlib.sha256()
    with resolved.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != manifest.weights_sha256:
        raise VehicleDetectionError("Model weights SHA-256 does not match the manifest.")
    return resolved


class VehicleDetectionService:
    """Run one independently versioned detector and return inspectable stage evidence."""

    def __init__(
        self,
        *,
        manifest: ModelPackageManifest,
        weights_root: Path,
        predictor: VehiclePredictor,
        requested_device: str = "auto",
        available_devices: Sequence[str] = (),
        confidence_threshold: float = 0.5,
        maximum_input_bytes: int = 64 * 1024 * 1024,
        maximum_detections: int = 500,
        supported_runtimes: Sequence[str] = ("onnxruntime",),
        supported_architectures: Sequence[str] = ("yolo", "yolox"),
    ) -> None:
        if (
            isinstance(confidence_threshold, bool)
            or not isinstance(confidence_threshold, (int, float))
            or not 0.0 <= confidence_threshold <= 1.0
        ):
            raise ValueError("confidence_threshold must be a number between 0 and 1.")
        if maximum_input_bytes <= 0 or not 1 <= maximum_detections <= 500:
            raise ValueError("Input and detection limits must be positive and bounded.")
        self.manifest = manifest
        self.weights_path = verify_model_weights(
            manifest,
            weights_root,
            supported_runtimes=supported_runtimes,
            supported_architectures=supported_architectures,
        )
        if not callable(getattr(predictor, "load", None)) or not callable(
            getattr(predictor, "predict", None)
        ):
            raise TypeError("predictor must implement load(weights_path, manifest=...) and predict(...).")
        self.device = resolve_inference_device(requested_device, available_devices)
        predictor.load(
            self.weights_path,
            manifest=manifest,
            requested_device=requested_device,
        )
        predictor_device = getattr(predictor, "selected_device", None)
        selected_device = predictor_device or self.device.selected
        fallback_reason = (
            getattr(predictor, "fallback_reason", None)
            if predictor_device is not None
            else self.device.fallback_reason
        )
        if selected_device not in {"cpu", "cuda"}:
            raise VehicleDetectionError("Predictor selected an unsupported inference device.")
        self.device = DeviceDecision(requested_device, selected_device, fallback_reason)
        self.predictor = predictor
        self.confidence_threshold = confidence_threshold
        self.maximum_input_bytes = maximum_input_bytes
        self.maximum_detections = maximum_detections
        labels = manifest.output_schema.get("labels")
        if (
            manifest.output_schema.get("task") != "object_detection"
            or manifest.output_schema.get("coordinate_space") != "normalized"
            or not isinstance(labels, list)
            or not labels
            or any(not isinstance(label, str) or not label.strip() for label in labels)
            or len(set(labels)) != len(labels)
        ):
            raise VehicleDetectionError(
                "Vehicle detector output_schema must declare unique labels, "
                "task='object_detection' and coordinate_space='normalized'."
            )
        self.labels = frozenset(labels)

    def detect(
        self,
        image_bytes: bytes,
        *,
        image_asset_id: str,
        image_sha256: str,
    ) -> StageResult:
        if not isinstance(image_bytes, bytes) or not image_bytes:
            raise VehicleDetectionError("A non-empty image byte payload is required.")
        if len(image_bytes) > self.maximum_input_bytes:
            raise VehicleDetectionError("Image input exceeds the configured byte limit.")
        try:
            canonical_asset_id = str(UUID(image_asset_id))
        except (ValueError, TypeError, AttributeError) as exc:
            raise VehicleDetectionError("image_asset_id must be a canonical UUID.") from exc
        actual_image_hash = hashlib.sha256(image_bytes).hexdigest()
        if actual_image_hash != image_sha256:
            raise VehicleDetectionError("Image SHA-256 does not match the registered asset reference.")

        raw = self.predictor.predict(image_bytes, device=self.device.selected)
        predictor_device = getattr(self.predictor, "selected_device", None)
        selected_device = predictor_device or self.device.selected
        fallback_reason = (
            getattr(self.predictor, "fallback_reason", None)
            if predictor_device is not None
            else self.device.fallback_reason
        )
        self.device = DeviceDecision(
            self.device.requested,
            selected_device,
            fallback_reason,
        )
        if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)):
            raise VehicleDetectionError("Predictor must return a sequence of detections.")
        if len(raw) > self.maximum_detections:
            raise VehicleDetectionError("Predictor exceeded the maximum detection count.")

        detections: list[VehicleDetection] = []
        for index, item in enumerate(raw):
            if not isinstance(item, Mapping):
                raise VehicleDetectionError(f"Detection {index} must be an object.")
            label = item.get("label")
            if not isinstance(label, str) or label not in self.labels:
                raise VehicleDetectionError(f"Detection {index} has an unknown class label.")
            values = [item.get(key) for key in ("confidence", "x", "y", "width", "height")]
            if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in values):
                raise VehicleDetectionError(f"Detection {index} contains non-numeric geometry or confidence.")
            confidence, x, y, width, height = (float(value) for value in values)
            if not all(0.0 <= value <= 1.0 for value in (confidence, x, y, width, height)):
                raise VehicleDetectionError(f"Detection {index} values must be between 0 and 1.")
            if width <= 0 or height <= 0 or x + width > 1 or y + height > 1:
                raise VehicleDetectionError(f"Detection {index} box must be positive and inside the image.")
            detections.append(VehicleDetection(label, confidence, x, y, width, height))

        maximum_confidence = max((item.confidence for item in detections), default=0.0)
        needs_review = not detections or maximum_confidence < self.confidence_threshold
        visualization = StageVisualization(
            image_asset_id=canonical_asset_id,
            image_sha256=actual_image_hash,
            boxes=tuple(
                {
                    "label": item.label,
                    "x": item.x,
                    "y": item.y,
                    "width": item.width,
                    "height": item.height,
                    "confidence": item.confidence,
                }
                for item in detections
            ),
        )
        return StageResult(
            stage_key="vehicle_detection",
            status=StageStatus.REVIEW_REQUIRED if needs_review else StageStatus.COMPLETED,
            input_ref=f"asset://{canonical_asset_id}",
            output_ref=f"model://{self.manifest.package_id}@{self.manifest.version}",
            confidence=maximum_confidence,
            model_version=self.manifest.version,
            metrics={
                "detection_count": len(detections),
                "mean_confidence": (
                    sum(item.confidence for item in detections) / len(detections)
                    if detections
                    else 0.0
                ),
                "device": self.device.selected,
                "gpu_fallback": self.device.fallback_reason or "",
                "weights_sha256": self.manifest.weights_sha256,
                "runtime": self.manifest.runtime,
                "runtime_version": str(getattr(self.predictor, "runtime_version", "unknown")),
                "architecture": self.manifest.architecture,
            },
            data={
                "detections": [item.as_dict() for item in detections],
                "visualization": visualization.to_dict(),
            },
            warnings=(
                (("No vehicle detections; human review required.",) if not detections else ())
                + ((self.device.fallback_reason,) if self.device.fallback_reason else ())
            ),
        )
