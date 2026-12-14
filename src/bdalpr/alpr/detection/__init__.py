"""Independent ALPR detection modules."""

from bdalpr.alpr.detection.onnx_yolox import OnnxRuntimeYoloXPredictor
from bdalpr.alpr.detection.vehicle_detection import (
    DeviceDecision,
    VehicleDetection,
    VehicleDetectionError,
    VehicleDetectionService,
    resolve_inference_device,
)

__all__ = [
    "DeviceDecision",
    "VehicleDetection",
    "VehicleDetectionError",
    "OnnxRuntimeYoloXPredictor",
    "VehicleDetectionService",
    "resolve_inference_device",
]
