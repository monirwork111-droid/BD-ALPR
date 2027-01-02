"""Tests for conservative OCR fusion, temporal consensus and final decision policy."""
from __future__ import annotations

import pytest

from bdalpr.alpr.recognition_logic import (
    DecisionStatus,
    OcrHypothesis,
    RecognitionLogicError,
    combine_temporal_observations,
    decide_recognition,
    fuse_ocr_hypotheses,
)


def test_fusion_accepts_same_candidate_from_independent_ocr_modules():
    result = fuse_ocr_hypotheses([
        OcrHypothesis("ঢাকা-ম ১২-১২৩৪", 0.94, "bangla_ocr"),
        OcrHypothesis("ঢাকা-ম ১২-১২৩৪", 0.96, "digit_ocr"),
    ])
    assert result.selected_text == "ঢাকা-ম ১২-১২৩৪"
    assert result.agreement == 1
    assert result.review_required is False


def test_fusion_preserves_disagreement_and_requires_review():
    result = fuse_ocr_hypotheses([
        OcrHypothesis("ঢাকা-ম ১২-১২৩৪", 0.91, "bangla_ocr"),
        OcrHypothesis("ঢাকা-ম ১২-১২৩৫", 0.90, "digit_ocr"),
    ])
    assert result.selected_text
    assert result.review_required is True
    assert result.reason == "candidate_disagreement"
    assert len(result.candidates) == 2


def test_fusion_empty_hypothesis_requires_review():
    assert fuse_ocr_hypotheses([]).review_required


def test_temporal_consensus_requires_more_than_one_matching_frame():
    result = combine_temporal_observations([
        OcrHypothesis("PLATE-1234", 0.92, "ocr_full_plate", "frame-1"),
        OcrHypothesis("PLATE-1234", 0.94, "ocr_full_plate", "frame-2"),
        OcrHypothesis("PLATE-1234", 0.93, "ocr_full_plate", "frame-3"),
    ])
    assert result.selected_text == "PLATE-1234"
    assert result.agreement == 1
    assert result.review_required is False


def test_temporal_conflict_requires_review():
    result = combine_temporal_observations([
        OcrHypothesis("PLATE-1234", 0.92, "ocr_full_plate", "frame-1"),
        OcrHypothesis("PLATE-1235", 0.94, "ocr_full_plate", "frame-2"),
    ])
    assert result.review_required
    assert result.reason == "frame_disagreement"


def test_final_decision_fails_closed_on_any_incomplete_evidence():
    result = decide_recognition(
        plate_text="PLATE-1234",
        confidence=0.99,
        quality=0.95,
        validation_status="accepted",
        upstream_statuses=["completed", "not_implemented"],
    )
    assert result.status is DecisionStatus.NEED_REVIEW
    assert "upstream_incomplete" in result.reasons


def test_final_decision_accepts_only_threshold_passing_complete_inputs():
    result = decide_recognition(
        plate_text="PLATE-1234",
        confidence=0.97,
        quality=0.91,
        validation_status="accepted",
        upstream_statuses=["completed"] * 14,
        confidence_calibrated=True,
    )
    assert result.status is DecisionStatus.ACCEPTED


def test_invalid_ocr_hypothesis_confidence_rejected():
    with pytest.raises(RecognitionLogicError):
        OcrHypothesis("text", float("nan"), "bangla_ocr")


def test_final_decision_does_not_auto_accept_uncalibrated_scores():
    result = decide_recognition(
        plate_text="PLATE-1234", confidence=0.99, quality=0.95,
        validation_status="accepted", upstream_statuses=["completed"] * 14,
    )
    assert result.status is DecisionStatus.NEED_REVIEW
    assert "confidence_not_calibrated" in result.reasons



def test_temporal_consensus_tie_break_is_deterministic():
    result = combine_temporal_observations([
        OcrHypothesis("PLATE-1234", 0.92, "ocr_full_plate", "frame-1"),
        OcrHypothesis("PLATE-1235", 0.94, "ocr_full_plate", "frame-2"),
    ])
    # Equal vote counts retain the established lexical tie-break.
    assert result.selected_text == "PLATE-1235"
    assert result.review_required is True
    assert result.reason == "frame_disagreement"
