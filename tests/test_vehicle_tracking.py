"""Tests for normalized IoU vehicle track association."""
from __future__ import annotations

import pytest

from bdalpr.alpr.tracking import BoxDetection, TrackingError, intersection_over_union, track_vehicle_detections


def _box(x, y=0.1, width=0.2, height=0.2, label="car"):
    return BoxDetection(label, 0.9, x, y, width, height)


def test_iou_identical_boxes_is_one():
    assert intersection_over_union(_box(0.1), _box(0.1)) == pytest.approx(1.0)


def test_tracker_keeps_id_for_overlapping_vehicle_across_frames():
    observations = track_vehicle_detections([[_box(0.1)], [_box(0.12)], [_box(0.13)]])
    assert [item.track_id for item in observations] == [1, 1, 1]
    assert observations[0].is_new_track
    assert not observations[1].is_new_track


def test_tracker_assigns_new_id_when_detections_do_not_overlap():
    observations = track_vehicle_detections([[_box(0.1)], [_box(0.7)]])
    assert observations[0].track_id != observations[1].track_id
    assert observations[1].is_new_track


def test_tracker_does_not_match_different_vehicle_classes():
    observations = track_vehicle_detections([[_box(0.1, label="car")], [_box(0.1, label="bus")]])
    assert observations[0].track_id != observations[1].track_id


def test_detection_rejects_out_of_bounds_normalized_box():
    with pytest.raises(TrackingError):
        _box(0.9, width=0.2)
