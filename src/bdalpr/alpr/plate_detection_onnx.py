"""Manifest-driven ONNX plate detector adapter with bounded, inspectable outputs.

This runtime is an inference boundary only: it does not include trained weights or
claim production Bangladesh plate detection accuracy. The model's output layout
must be declared in its package manifest rather than guessed at runtime.
"""
from __future__ import annotations

import hashlib
import io
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageOps


class PlateDetectorError(ValueError):
    """Invalid image, model, manifest or inference output."""


@dataclass(frozen=True, slots=True)
class PlateDetectorConfig:
    input_width: int
    input_height: int
    input_name: str
    output_name: str
    output_format: str = "xywh_score_class"
    score_threshold: float = 0.35
    nms_iou_threshold: float = 0.45
    max_detections: int = 100
    max_image_bytes: int = 32 * 1024 * 1024
    max_pixels: int = 20_000_000
    labels: tuple[str, ...] = ("license_plate",)
    model_id: str = "plate-detector"
    model_version: str = "unversioned"

    def __post_init__(self) -> None:
        if self.input_width < 32 or self.input_height < 32:
            raise PlateDetectorError("Model input dimensions must be at least 32x32.")
        if not self.input_name.strip() or not self.output_name.strip():
            raise PlateDetectorError("ONNX input and output names are required.")
        if self.output_format not in {"xywh_score_class", "xywh_objectness_class_scores"}:
            raise PlateDetectorError("Unsupported output tensor format.")
        if not 0 < self.score_threshold <= 1 or not 0 < self.nms_iou_threshold <= 1:
            raise PlateDetectorError("Score and NMS thresholds must be in (0, 1].")
        if not 1 <= self.max_detections <= 1000:
            raise PlateDetectorError("max_detections must be between 1 and 1000.")
        if not self.labels or any(not item.strip() for item in self.labels):
            raise PlateDetectorError("At least one non-empty model label is required.")


@dataclass(frozen=True, slots=True)
class PlateDetection:
    label: str
    confidence: float
    x: float
    y: float
    width: float
    height: float

    def as_dict(self) -> dict[str, str | float]:
        return {
            "label": self.label, "confidence": self.confidence,
            "x": self.x, "y": self.y, "width": self.width, "height": self.height,
        }


@dataclass(frozen=True, slots=True)
class PlateDetectionReport:
    detections: tuple[PlateDetection, ...]
    model_id: str
    model_version: str
    model_sha256: str
    runtime: str
    provider: str
    confidence_calibrated: bool = False
    method: str = "onnx_manifest_plate_detector_v1"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    iw, ih = max(0.0, min(ax2, bx2) - max(ax1, bx1)), max(0.0, min(ay2, by2) - max(ay1, by1))
    intersection = iw * ih
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - intersection
    return intersection / union if union > 0 else 0.0


class OnnxPlateDetector:
    """Run an explicitly declared ONNX detector; inject session_factory for tests."""

    def __init__(
        self,
        model_path: str | Path,
        config: PlateDetectorConfig,
        *,
        session_factory: Callable[..., Any] | None = None,
        providers: tuple[str, ...] = ("CPUExecutionProvider",),
    ) -> None:
        self.model_path = Path(model_path).resolve()
        self.config = config
        if not self.model_path.is_file() or self.model_path.is_symlink():
            raise PlateDetectorError("Model path must point to a regular non-symlink file.")
        if self.model_path.stat().st_size <= 0:
            raise PlateDetectorError("Model file is empty.")
        if session_factory is None:
            try:
                import onnxruntime as ort
            except ImportError as exc:
                raise PlateDetectorError("Install the inference extra to use ONNX models.") from exc
            session_factory = ort.InferenceSession
        try:
            self.session = session_factory(str(self.model_path), providers=list(providers))
        except Exception as exc:  # noqa: BLE001
            raise PlateDetectorError("ONNX session could not be initialized.") from exc
        self.providers = tuple(self.session.get_providers()) if hasattr(self.session, "get_providers") else providers
        self.model_sha256 = _sha256_file(self.model_path)

    def _preprocess(self, image_bytes: bytes):
        try:
            import numpy as np
        except ImportError as exc:
            raise PlateDetectorError("NumPy is required for ONNX inference.") from exc
        if not isinstance(image_bytes, bytes) or not image_bytes or len(image_bytes) > self.config.max_image_bytes:
            raise PlateDetectorError("Image is empty or exceeds the configured byte limit.")
        try:
            with Image.open(io.BytesIO(image_bytes)) as source:
                source.verify()
            with Image.open(io.BytesIO(image_bytes)) as source:
                if source.width < 1 or source.height < 1 or source.width * source.height > self.config.max_pixels:
                    raise PlateDetectorError("Image dimensions exceed the configured limit.")
                source.load()
                original_size = source.size
                image = source.convert("RGB").resize(
                    (self.config.input_width, self.config.input_height), Image.Resampling.BILINEAR
                )
        except PlateDetectorError:
            raise
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            raise PlateDetectorError("Input image could not be safely decoded.") from exc
        array = np.asarray(image, dtype=np.float32) / 255.0
        tensor = np.transpose(array, (2, 0, 1))[None, ...]
        return tensor, original_size

    def _decode(self, output: Any, original_size: tuple[int, int]) -> list[PlateDetection]:
        import numpy as np
        values = np.asarray(output)
        if values.ndim == 3 and values.shape[0] == 1:
            values = values[0]
        if values.ndim != 2 or values.shape[0] > 100_000:
            raise PlateDetectorError("Detector output must be a bounded [N, attributes] tensor.")
        required = 6 if self.config.output_format == "xywh_score_class" else 5 + len(self.config.labels)
        if values.shape[1] < required:
            raise PlateDetectorError("Detector output has fewer attributes than the manifest declares.")
        if not np.isfinite(values).all():
            raise PlateDetectorError("Detector output contains NaN or infinity.")
        image_width, image_height = original_size
        detections: list[PlateDetection] = []
        candidates: list[tuple[float, int, tuple[float, float, float, float]]] = []
        for row in values:
            cx, cy, bw, bh = (float(row[i]) for i in range(4))
            if self.config.output_format == "xywh_score_class":
                score, class_id = float(row[4]), int(row[5])
            else:
                objectness = float(row[4])
                scores = row[5:5 + len(self.config.labels)]
                class_id = int(np.argmax(scores))
                score = objectness * float(scores[class_id])
            if not math.isfinite(score) or not 0 <= score <= 1 or score < self.config.score_threshold:
                continue
            if class_id < 0 or class_id >= len(self.config.labels) or bw <= 0 or bh <= 0:
                continue
            # Tensor coordinates are normalized to the model input. Stretch resize is explicit.
            x1 = max(0.0, min(1.0, (cx - bw / 2) * image_width / self.config.input_width))
            y1 = max(0.0, min(1.0, (cy - bh / 2) * image_height / self.config.input_height))
            x2 = max(0.0, min(1.0, (cx + bw / 2) * image_width / self.config.input_width))
            y2 = max(0.0, min(1.0, (cy + bh / 2) * image_height / self.config.input_height))
            if x2 <= x1 or y2 <= y1:
                continue
            candidates.append((score, class_id, (x1, y1, x2, y2)))
        candidates.sort(key=lambda item: item[0], reverse=True)
        kept: list[tuple[float, int, tuple[float, float, float, float]]] = []
        for candidate in candidates:
            if any(candidate[1] == prior[1] and _iou(candidate[2], prior[2]) > self.config.nms_iou_threshold
                   for prior in kept):
                continue
            kept.append(candidate)
            if len(kept) >= self.config.max_detections:
                break
        for score, class_id, (x1, y1, x2, y2) in kept:
            detections.append(PlateDetection(
                self.config.labels[class_id], round(score, 6), round(x1, 6), round(y1, 6),
                round(x2 - x1, 6), round(y2 - y1, 6),
            ))
        return detections

    def predict(self, image_bytes: bytes) -> PlateDetectionReport:
        tensor, original_size = self._preprocess(image_bytes)
        try:
            outputs = self.session.run([self.config.output_name], {self.config.input_name: tensor})
        except Exception as exc:  # noqa: BLE001
            raise PlateDetectorError("ONNX inference failed.") from exc
        if not isinstance(outputs, (list, tuple)) or len(outputs) != 1:
            raise PlateDetectorError("ONNX session returned an unexpected output collection.")
        detections = self._decode(outputs[0], original_size)
        return PlateDetectionReport(
            tuple(detections), self.config.model_id, self.config.model_version,
            self.model_sha256, "onnxruntime", self.providers[0] if self.providers else "unknown",
        )
