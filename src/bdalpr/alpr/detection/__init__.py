"""Independent ALPR detection modules."""

from bdalpr.alpr.detection.vehicle_detection import (
    DeviceDecision,
    VehicleDetection,
    VehicleDetectionError,
    VehicleDetectionService,
    resolve_inference_device,
)
from bdalpr.alpr.detection.onnx_yolox import OnnxRuntimeYoloXPredictor

__all__ = [
    "DeviceDecision",
    "VehicleDetection",
    "VehicleDetectionError",
    "VehicleDetectionService",
    "OnnxRuntimeYoloXPredictor",
    "resolve_inference_device",
]
