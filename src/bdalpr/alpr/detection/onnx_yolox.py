"""ONNX Runtime adapter for YOLOX-style decoded object-detection tensors.

The adapter consumes an explicitly declared tensor contract. It does not bundle
or assume any pretrained weights; callers must provide a separately licensed
ONNX artifact and matching manifest.
"""

from __future__ import annotations

from collections.abc import Mapping
from io import BytesIO
from pathlib import Path
from typing import Any

from bdalpr.hub.manifest import ModelPackageManifest, PackageFormat
from bdalpr.alpr.detection.vehicle_detection import VehicleDetectionError


class OnnxRuntimeYoloXPredictor:
    """CPU-first ONNX Runtime adapter for decoded YOLOX output tensors."""

    def __init__(
        self,
        *,
        score_threshold: float = 0.25,
        nms_iou_threshold: float = 0.45,
        maximum_candidates: int = 10_000,
        maximum_detections: int = 500,
        intra_op_num_threads: int = 1,
        inter_op_num_threads: int = 1,
        maximum_image_pixels: int = 50_000_000,
        ort_module: Any | None = None,
    ) -> None:
        for name, value in (
            ("score_threshold", score_threshold),
            ("nms_iou_threshold", nms_iou_threshold),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
                raise ValueError(f"{name} must be between 0 and 1.")
        if maximum_candidates < 1 or maximum_detections < 1:
            raise ValueError("Detection limits must be positive.")
        if not 1 <= intra_op_num_threads <= 64 or not 1 <= inter_op_num_threads <= 64:
            raise ValueError("ONNX Runtime thread limits must be between 1 and 64.")
        if maximum_image_pixels < 1:
            raise ValueError("maximum_image_pixels must be positive.")

        self.score_threshold = float(score_threshold)
        self.nms_iou_threshold = float(nms_iou_threshold)
        self.maximum_candidates = maximum_candidates
        self.maximum_detections = maximum_detections
        self.intra_op_num_threads = intra_op_num_threads
        self.inter_op_num_threads = inter_op_num_threads
        self.maximum_image_pixels = maximum_image_pixels
        self._ort_module = ort_module
        self._np = None
        self._session = None
        self._weights_path: Path | None = None
        self._manifest: ModelPackageManifest | None = None
        self._input_name: str | None = None
        self._output_name: str | None = None
        self._width = 0
        self._height = 0
        self._labels: tuple[str, ...] = ()
        self._requested_device = "cpu"
        self.selected_device = "cpu"
        self.fallback_reason: str | None = None

    def _dependencies(self):
        if self._ort_module is None:
            try:
                import onnxruntime as ort
            except ImportError as exc:
                raise VehicleDetectionError(
                    "ONNX Runtime is not installed. Install the 'inference' extra."
                ) from exc
            self._ort_module = ort
        if self._np is None:
            try:
                import numpy as np
            except ImportError as exc:
                raise VehicleDetectionError(
                    "NumPy is not installed. Install the 'inference' extra."
                ) from exc
            self._np = np
        return self._ort_module, self._np

    def load(
        self,
        weights_path: Path,
        *,
        manifest: ModelPackageManifest,
        requested_device: str,
    ) -> None:
        if requested_device not in {"auto", "cpu", "cuda"}:
            raise VehicleDetectionError("requested_device must be auto, cpu or cuda.")
        if (
            manifest.format is not PackageFormat.ONNX
            or manifest.runtime != "onnxruntime"
            or manifest.architecture != "yolox"
        ):
            raise VehicleDetectionError(
                "Adapter requires an ONNX/onnxruntime manifest with architecture='yolox'."
            )
        input_schema = manifest.input_schema
        output_schema = manifest.output_schema
        preprocessing = manifest.preprocessing
        width = input_schema.get("width")
        height = input_schema.get("height")
        labels = output_schema.get("labels")
        if (
            isinstance(width, bool)
            or not isinstance(width, int)
            or not 32 <= width <= 4096
            or isinstance(height, bool)
            or not isinstance(height, int)
            or not 32 <= height <= 4096
        ):
            raise VehicleDetectionError("Model input_schema must declare width/height from 32 to 4096.")
        if input_schema.get("layout") != "NCHW" or input_schema.get("dtype") != "float32":
            raise VehicleDetectionError("Only float32 NCHW ONNX model inputs are supported.")
        if input_schema.get("color") != "RGB":
            raise VehicleDetectionError("input_schema.color must be RGB.")
        if preprocessing.get("normalization") != "zero_to_one":
            raise VehicleDetectionError("Preprocessing must declare normalization='zero_to_one'.")
        if preprocessing.get("resize") != "letterbox":
            raise VehicleDetectionError("Preprocessing must declare resize='letterbox'.")
        if preprocessing.get("letterbox_value") != 114:
            raise VehicleDetectionError("preprocessing.letterbox_value must be 114.")
        if output_schema.get("tensor_format") != "yolox_decoded":
            raise VehicleDetectionError("Output tensor_format must be 'yolox_decoded'.")
        if output_schema.get("tensor_coordinate_space") != "letterboxed_pixels":
            raise VehicleDetectionError(
                "YOLOX tensor_coordinate_space must be 'letterboxed_pixels'."
            )
        if (
            not isinstance(labels, list)
            or not labels
            or any(not isinstance(label, str) or not label.strip() for label in labels)
            or len(set(labels)) != len(labels)
        ):
            raise VehicleDetectionError("Model output_schema must declare unique non-empty labels.")

        ort, _ = self._dependencies()
        self.runtime_version = str(getattr(ort, "__version__", "unknown"))
        options = ort.SessionOptions()
        options.intra_op_num_threads = self.intra_op_num_threads
        options.inter_op_num_threads = self.inter_op_num_threads
        options.log_severity_level = 3
        self._weights_path = weights_path
        self._manifest = manifest
        self._width = width
        self._height = height
        self._labels = tuple(labels)
        self._requested_device = requested_device
        self._session_options = options
        available = set(ort.get_available_providers())
        use_cuda = requested_device in {"auto", "cuda"} and "CUDAExecutionProvider" in available
        if requested_device == "cuda" and not use_cuda:
            self.fallback_reason = "CUDAExecutionProvider unavailable; CPU selected."
        if use_cuda:
            try:
                self._create_session(["CUDAExecutionProvider", "CPUExecutionProvider"])
                self.selected_device = "cuda"
            except Exception as exc:  # noqa: BLE001 - retry on CPU when GPU initialization fails
                self.fallback_reason = (
                    f"CUDA session initialization failed ({type(exc).__name__}); CPU selected."
                )
                self._create_session(["CPUExecutionProvider"])
                self.selected_device = "cpu"
        else:
            self._create_session(["CPUExecutionProvider"])
            self.selected_device = "cpu"

    def _create_session(self, providers: list[str]) -> None:
        ort, _ = self._dependencies()
        if self._weights_path is None:
            raise VehicleDetectionError("Model weights have not been assigned.")
        session = ort.InferenceSession(
            str(self._weights_path),
            sess_options=self._session_options,
            providers=providers,
        )
        inputs = session.get_inputs()
        outputs = session.get_outputs()
        if len(inputs) != 1:
            raise VehicleDetectionError("Model must expose exactly one image input tensor.")
        if not outputs:
            raise VehicleDetectionError("Model must expose at least one output tensor.")
        input_name = self._manifest.input_schema.get("tensor_name") if self._manifest else None
        output_name = self._manifest.output_schema.get("tensor_name") if self._manifest else None
        input_names = {item.name for item in inputs}
        output_names = {item.name for item in outputs}
        if input_name is None:
            input_name = inputs[0].name
        if output_name is None:
            if len(outputs) != 1:
                raise VehicleDetectionError(
                    "Model has multiple outputs; output_schema.tensor_name is required."
                )
            output_name = outputs[0].name
        if input_name not in input_names or output_name not in output_names:
            raise VehicleDetectionError("Manifest tensor_name does not match the ONNX model.")
        input_node = next(item for item in inputs if item.name == input_name)
        output_node = next(item for item in outputs if item.name == output_name)
        if getattr(input_node, "type", None) != "tensor(float)":
            raise VehicleDetectionError("ONNX image input must be a float32 tensor.")
        input_shape = getattr(input_node, "shape", None)
        if not isinstance(input_shape, (list, tuple)) or len(input_shape) != 4:
            raise VehicleDetectionError("ONNX image input must be a rank-4 NCHW tensor.")
        expected_dimensions = (1, 3, self._height, self._width)
        for index, (actual, expected) in enumerate(zip(input_shape, expected_dimensions, strict=True)):
            is_dynamic = actual is None or actual == -1 or isinstance(actual, str)
            if not is_dynamic and actual != expected:
                raise VehicleDetectionError(
                    f"ONNX image input dimension {index} does not match the manifest."
                )
        output_type = getattr(output_node, "type", None)
        if output_type not in {"tensor(float)", "tensor(float16)"}:
            raise VehicleDetectionError("YOLOX output must be a float32 or float16 tensor.")
        output_shape = getattr(output_node, "shape", None)
        if not isinstance(output_shape, (list, tuple)) or len(output_shape) not in {2, 3}:
            raise VehicleDetectionError("YOLOX output must be a rank-2 or rank-3 tensor.")
        output_width = output_shape[-1]
        output_width_is_dynamic = (
            output_width is None or output_width == -1 or isinstance(output_width, str)
        )
        if not output_width_is_dynamic and output_width != 5 + len(self._labels):
            raise VehicleDetectionError("YOLOX output class dimension does not match the manifest.")
        self._input_name = input_name
        self._output_name = output_name
        self._session = session

    def _preprocess(self, image_bytes: bytes):
        np = self._np
        try:
            from PIL import Image, ImageOps
            with Image.open(BytesIO(image_bytes)) as opened:
                if opened.width * opened.height > self.maximum_image_pixels:
                    raise VehicleDetectionError("Decoded image exceeds the configured pixel limit.")
                image = ImageOps.exif_transpose(opened)
                if image.width * image.height > self.maximum_image_pixels:
                    raise VehicleDetectionError("Decoded image exceeds the configured pixel limit.")
                image.load()
                original_width, original_height = image.size
                rgb = image.convert("RGB")
        except VehicleDetectionError:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize malformed image failures
            raise VehicleDetectionError("Image bytes are not a supported, decodable image.") from exc

        scale = min(self._width / original_width, self._height / original_height)
        resized_width = max(1, min(self._width, round(original_width * scale)))
        resized_height = max(1, min(self._height, round(original_height * scale)))
        resized = rgb.resize((resized_width, resized_height), Image.Resampling.BILINEAR)
        canvas = Image.new("RGB", (self._width, self._height), (114, 114, 114))
        pad_x = (self._width - resized_width) // 2
        pad_y = (self._height - resized_height) // 2
        canvas.paste(resized, (pad_x, pad_y))
        array = np.asarray(canvas, dtype=np.float32) / np.float32(255.0)
        tensor = np.transpose(array, (2, 0, 1))[None, ...]
        return tensor, (original_width, original_height, scale, pad_x, pad_y)

    def predict(self, image_bytes: bytes, *, device: str):
        if self._session is None or self._input_name is None or self._output_name is None:
            raise VehicleDetectionError("ONNX model has not been loaded.")
        if device not in {"cpu", "cuda"}:
            raise VehicleDetectionError("Inference device must be cpu or cuda.")
        tensor, transform = self._preprocess(image_bytes)
        try:
            output = self._session.run([self._output_name], {self._input_name: tensor})[0]
        except Exception as exc:  # noqa: BLE001 - recover to CPU if GPU execution fails
            if self.selected_device != "cuda":
                raise VehicleDetectionError("ONNX Runtime inference failed on CPU.") from exc
            self.fallback_reason = (
                f"CUDA inference failed ({type(exc).__name__}); retried on CPU."
            )
            try:
                self._create_session(["CPUExecutionProvider"])
                self.selected_device = "cpu"
                output = self._session.run([self._output_name], {self._input_name: tensor})[0]
            except Exception as cpu_exc:  # noqa: BLE001
                raise VehicleDetectionError("ONNX Runtime inference failed on CPU fallback.") from cpu_exc
        return self._decode(output, transform)

    def _decode(self, output: Any, transform):
        np = self._np
        array = np.asarray(output)
        if array.ndim == 3 and array.shape[0] == 1:
            array = array[0]
        if array.ndim != 2 or array.shape[1] != 5 + len(self._labels):
            raise VehicleDetectionError(
                "YOLOX output must have shape [N, 5 + number_of_labels] or [1, N, 5 + labels]."
            )
        if array.shape[0] > self.maximum_candidates:
            raise VehicleDetectionError("YOLOX output exceeds the maximum candidate count.")
        if not np.isfinite(array).all():
            raise VehicleDetectionError("YOLOX output contains NaN or infinite values.")
        original_width, original_height, scale, pad_x, pad_y = transform
        candidates: list[dict[str, float | str]] = []
        for row in array:
            objectness = float(row[4])
            class_scores = row[5:]
            class_index = int(np.argmax(class_scores))
            confidence = objectness * float(class_scores[class_index])
            if (
                not 0.0 <= objectness <= 1.0
                or not np.logical_and(class_scores >= 0.0, class_scores <= 1.0).all()
            ):
                raise VehicleDetectionError("YOLOX objectness and class scores must be probabilities.")
            if confidence < self.score_threshold:
                continue
            center_x, center_y, box_width, box_height = (float(value) for value in row[:4])
            if box_width <= 0 or box_height <= 0:
                continue
            left = max(0.0, min(float(original_width), (center_x - box_width / 2 - pad_x) / scale))
            top = max(0.0, min(float(original_height), (center_y - box_height / 2 - pad_y) / scale))
            right = max(0.0, min(float(original_width), (center_x + box_width / 2 - pad_x) / scale))
            bottom = max(0.0, min(float(original_height), (center_y + box_height / 2 - pad_y) / scale))
            if right <= left or bottom <= top:
                continue
            candidates.append(
                {
                    "label": self._labels[class_index],
                    "confidence": confidence,
                    "x": left / original_width,
                    "y": top / original_height,
                    "width": (right - left) / original_width,
                    "height": (bottom - top) / original_height,
                    "_left": left,
                    "_top": top,
                    "_right": right,
                    "_bottom": bottom,
                }
            )

        kept: list[dict[str, float | str]] = []
        for label in self._labels:
            same_class = [
                item for item in candidates if item["label"] == label
            ]
            if not same_class:
                continue
            same_class.sort(
                key=lambda item: float(item["confidence"]),
                reverse=True,
            )
            same_class = same_class[: self.maximum_candidates]
            boxes = np.asarray(
                [
                    [
                        item["_left"],
                        item["_top"],
                        item["_right"],
                        item["_bottom"],
                    ]
                    for item in same_class
                ],
                dtype=np.float32,
            )
            scores = np.asarray(
                [item["confidence"] for item in same_class],
                dtype=np.float32,
            )
            order = np.argsort(-scores, kind="stable")
            while order.size and len(kept) < self.maximum_detections:
                best_index = int(order[0])
                kept.append(same_class[best_index])
                remaining = order[1:]
                if not remaining.size:
                    break
                best = boxes[best_index]
                other = boxes[remaining]
                left_top = np.maximum(best[:2], other[:, :2])
                right_bottom = np.minimum(best[2:], other[:, 2:])
                intersection_size = np.maximum(0.0, right_bottom - left_top)
                intersection = intersection_size[:, 0] * intersection_size[:, 1]
                best_area = (best[2] - best[0]) * (best[3] - best[1])
                other_size = np.maximum(0.0, other[:, 2:] - other[:, :2])
                other_area = other_size[:, 0] * other_size[:, 1]
                union = best_area + other_area - intersection
                iou = np.divide(
                    intersection,
                    union,
                    out=np.zeros_like(intersection),
                    where=union > 0,
                )
                order = remaining[iou <= self.nms_iou_threshold]
            if len(kept) >= self.maximum_detections:
                break
        kept.sort(key=lambda item: float(item["confidence"]), reverse=True)
        return [
            {
                "label": str(item["label"]),
                "confidence": float(item["confidence"]),
                "x": float(item["x"]),
                "y": float(item["y"]),
                "width": float(item["width"]),
                "height": float(item["height"]),
            }
            for item in kept[: self.maximum_detections]
        ]
