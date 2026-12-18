"""ONNX CTC OCR inference adapter for plate-line character recognition.

This implements the model runtime/preprocessing/decoding boundary. It does not
ship trained weights or claim accuracy; callers must supply a vetted ONNX model
and its exact charset/blank-index metadata.
"""
from __future__ import annotations

import hashlib
import io
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, Sequence

from PIL import Image, ImageOps


class OcrModelError(ValueError):
    """Raised for unsafe model assets, invalid tensors or malformed OCR output."""


class OnnxSession(Protocol):
    def get_inputs(self) -> Sequence[object]: ...
    def get_outputs(self) -> Sequence[object]: ...
    def run(self, output_names: Sequence[str], input_feed: dict[str, object]) -> Sequence[object]: ...


@dataclass(frozen=True, slots=True)
class OcrModelConfig:
    input_width: int
    input_height: int
    charset: tuple[str, ...]
    blank_index: int
    input_name: str | None = None
    output_name: str | None = None
    grayscale: bool = True
    normalization: str = "zero_one"
    model_version: str = "unknown"

    def __post_init__(self) -> None:
        if self.input_width < 8 or self.input_height < 8:
            raise OcrModelError("OCR model input dimensions must be at least 8x8.")
        if not self.charset or any(not char for char in self.charset):
            raise OcrModelError("OCR charset must contain non-empty tokens.")
        if not 0 <= self.blank_index < len(self.charset):
            raise OcrModelError("CTC blank index must be inside the charset.")
        if self.normalization not in {"zero_one", "minus_one_one"}:
            raise OcrModelError("Unsupported OCR input normalization.")


@dataclass(frozen=True, slots=True)
class OcrPrediction:
    text: str
    confidence: float
    token_count: int
    model_version: str
    model_sha256: str
    decoder: str = "ctc_greedy_v1"

    def as_dict(self) -> dict[str, object]:
        return {
            "text": self.text,
            "confidence": self.confidence,
            "token_count": self.token_count,
            "model_version": self.model_version,
            "model_sha256": self.model_sha256,
            "decoder": self.decoder,
            "calibrated": False,
        }


def _load_onnx_session(model_path: Path) -> OnnxSession:
    try:
        import onnxruntime as ort
    except ImportError as exc:
        raise OcrModelError("ONNX Runtime is not installed; install the inference extra.") from exc
    if not model_path.is_file() or model_path.is_symlink():
        raise OcrModelError("OCR model path must be a regular, non-symlink file.")
    if model_path.stat().st_size <= 0:
        raise OcrModelError("OCR model file is empty.")
    return ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])


def _preprocess(image_bytes: bytes, config: OcrModelConfig):
    try:
        with Image.open(io.BytesIO(image_bytes)) as source:
            source.verify()
        with Image.open(io.BytesIO(image_bytes)) as source:
            source.load()
            image = source.convert("L" if config.grayscale else "RGB")
            image = ImageOps.fit(image, (config.input_width, config.input_height),
                                 method=Image.Resampling.BICUBIC, centering=(0.5, 0.5))
            import numpy as np
            tensor = np.asarray(image, dtype=np.float32) / 255.0
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise OcrModelError("OCR crop is not a valid safe image.") from exc
    if config.normalization == "minus_one_one":
        tensor = tensor * 2.0 - 1.0
    if config.grayscale:
        tensor = tensor[None, None, :, :]
    else:
        tensor = tensor.transpose(2, 0, 1)[None, :, :, :]
    return tensor


def _ctc_greedy_decode(logits, charset: Sequence[str], blank_index: int) -> tuple[str, float, int]:
    import numpy as np
    values = np.asarray(logits)
    if values.ndim == 3:
        if values.shape[0] != 1:
            raise OcrModelError("OCR model output batch must be exactly one.")
        values = values[0]
    if values.ndim != 2 or values.shape[1] != len(charset):
        raise OcrModelError("OCR output must have shape [time, charset_size].")
    if not np.isfinite(values).all():
        raise OcrModelError("OCR output contains NaN or infinite values.")
    # Accept logits or probabilities. Convert logits with stable softmax.
    row_sums = values.sum(axis=1)
    if (values < 0).any() or not np.allclose(row_sums, 1.0, atol=1e-3):
        shifted = values - values.max(axis=1, keepdims=True)
        exp = np.exp(shifted)
        values = exp / exp.sum(axis=1, keepdims=True)
    ids = values.argmax(axis=1).tolist()
    scores = values.max(axis=1).tolist()
    tokens: list[str] = []
    token_scores: list[float] = []
    previous = None
    for index, score in zip(ids, scores, strict=True):
        if index != previous and index != blank_index:
            tokens.append(charset[index])
            token_scores.append(float(score))
        previous = index
    confidence = sum(token_scores) / len(token_scores) if token_scores else 0.0
    return "".join(tokens), confidence, len(tokens)


class OnnxCtcOcr:
    """Load one exact ONNX OCR model and expose deterministic greedy CTC inference."""

    def __init__(self, model_path: Path, config: OcrModelConfig, session: OnnxSession | None = None):
        self.model_path = model_path
        self.config = config
        self.session = session or _load_onnx_session(model_path)
        digest = hashlib.sha256()\n        with model_path.open("rb") as model_stream:\n            for chunk in iter(lambda: model_stream.read(1024 * 1024), b""):\n                digest.update(chunk)\n        self.model_sha256 = digest.hexdigest()
        inputs = self.session.get_inputs()
        outputs = self.session.get_outputs()
        if not inputs or not outputs:
            raise OcrModelError("ONNX OCR model must expose at least one input and output.")
        self.input_name = config.input_name or getattr(inputs[0], "name", None)
        self.output_name = config.output_name or getattr(outputs[0], "name", None)
        if not self.input_name or not self.output_name:
            raise OcrModelError("ONNX input/output names could not be resolved.")

    def predict(self, crop_bytes: bytes) -> OcrPrediction:
        tensor = _preprocess(crop_bytes, self.config)
        outputs = self.session.run([self.output_name], {self.input_name: tensor})
        if not outputs:
            raise OcrModelError("ONNX OCR session returned no outputs.")
        text, confidence, token_count = _ctc_greedy_decode(
            outputs[0], self.config.charset, self.config.blank_index
        )
        return OcrPrediction(text, confidence, token_count, self.config.model_version,
                             self.model_sha256)
