"""Deterministic frame-to-frame vehicle track association using normalized boxes.

This is a lightweight IoU tracker, not a learned re-identification model. It
cannot bridge long occlusions or claim identity accuracy; low-association frames
are reported as new tracks and evidence remains inspectable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence


class TrackingError(ValueError):
    """Raised for malformed frame detections or tracker configuration."""


@dataclass(frozen=True, slots=True)
class BoxDetection:
    label: str
    confidence: float
    x: float
    y: float
    width: float
    height: float

    def __post_init__(self) -> None:
        if not self.label or not math.isfinite(self.confidence) or not 0 <= self.confidence <= 1:
            raise TrackingError("Detection label/confidence is invalid.")
        if any(not math.isfinite(v) for v in (self.x, self.y, self.width, self.height)):
            raise TrackingError("Detection box coordinates must be finite.")
        if self.width <= 0 or self.height <= 0 or self.x < 0 or self.y < 0:
            raise TrackingError("Detection box must have positive size and non-negative origin.")
        if self.x + self.width > 1.00001 or self.y + self.height > 1.00001:
            raise TrackingError("Detection box must be normalized to the 0..1 image bounds.")


@dataclass(frozen=True, slots=True)
class TrackObservation:
    frame_index: int
    track_id: int
    detection: BoxDetection
    iou: float
    is_new_track: bool


@dataclass(slots=True)
class _ActiveTrack:
    track_id: int
    detection: BoxDetection
    last_frame: int


def intersection_over_union(left: BoxDetection, right: BoxDetection) -> float:
    x1 = max(left.x, right.x)
    y1 = max(left.y, right.y)
    x2 = min(left.x + left.width, right.x + right.width)
    y2 = min(left.y + left.height, right.y + right.height)
    intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = left.width * left.height + right.width * right.height - intersection
    return intersection / union if union > 0 else 0.0


def track_vehicle_detections(
    frames: Sequence[Sequence[BoxDetection]],
    *,
    iou_threshold: float = 0.3,
    maximum_gap_frames: int = 2,
) -> tuple[TrackObservation, ...]:
    """Greedy one-to-one IoU association; each frame gets deterministic track IDs."""
    if not 0 <= iou_threshold <= 1 or maximum_gap_frames < 0:
        raise ValueError("Tracker thresholds are invalid.")
    active: dict[int, _ActiveTrack] = {}
    next_id = 1
    observations: list[TrackObservation] = []
    for frame_index, detections in enumerate(frames):
        candidates: list[tuple[float, int, int]] = []
        for track_id, track in active.items():
            if frame_index - track.last_frame > maximum_gap_frames + 1:
                continue
            for detection_index, detection in enumerate(detections):
                if detection.label != track.detection.label:
                    continue
                overlap = intersection_over_union(track.detection, detection)
                if overlap >= iou_threshold:
                    candidates.append((overlap, track_id, detection_index))
        candidates.sort(key=lambda item: (-item[0], item[1], item[2]))
        used_tracks: set[int] = set()
        used_detections: set[int] = set()
        matched: dict[int, tuple[int, float]] = {}
        for overlap, track_id, detection_index in candidates:
            if track_id in used_tracks or detection_index in used_detections:
                continue
            used_tracks.add(track_id)
            used_detections.add(detection_index)
            matched[detection_index] = (track_id, overlap)
        for detection_index, detection in enumerate(detections):
            if detection_index in matched:
                track_id, overlap = matched[detection_index]
                is_new = False
            else:
                track_id, overlap, is_new = next_id, 0.0, True
                next_id += 1
            active[track_id] = _ActiveTrack(track_id, detection, frame_index)
            observations.append(TrackObservation(frame_index, track_id, detection, overlap, is_new))
        active = {
            track_id: track for track_id, track in active.items()
            if frame_index - track.last_frame <= maximum_gap_frames + 1
        }
    return tuple(observations)
