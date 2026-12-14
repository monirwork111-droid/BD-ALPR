"""Independent ALPR detection modules."""

from bdalpr.alpr.detection.vehicle_detection import (
    DeviceDecision,
    VehicleDetection,
    VehicleDetectionService,
    resolve_inference_device,
)

__all__ = [
    "DeviceDecision",
    "VehicleDetection",
    "VehicleDetectionService",
    "resolve_inference_device",
]
