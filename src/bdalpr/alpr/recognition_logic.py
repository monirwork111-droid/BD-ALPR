"""Conservative OCR fusion, temporal consensus and evidence-gated decisions.

These are policy/algorithm utilities, not OCR inference. They require candidate
strings and confidence from separately implemented OCR modules and never create
characters that were not present in source hypotheses.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from typing import Sequence


class RecognitionLogicError(ValueError):
    """Raised when upstream recognition evidence is malformed."""


@dataclass(frozen=True, slots=True)
class OcrHypothesis:
    text: str
    confidence: float
    source_module: str
    frame_ref: str | None = None

    def __post_init__(self) -> None:
        if not self.text or not self.text.strip():
            raise RecognitionLogicError("OCR hypothesis text must not be empty.")
        if not math.isfinite(self.confidence) or not 0 <= self.confidence <= 1:
            raise RecognitionLogicError("OCR confidence must be finite and between 0 and 1.")
        if self.source_module not in {"bangla_ocr", "digit_ocr", "ocr_full_plate"}:
            raise RecognitionLogicError("OCR hypothesis source_module is not recognized.")


@dataclass(frozen=True, slots=True)
class FusionResult:
    candidates: tuple[OcrHypothesis, ...]
    selected_text: str | None
    agreement: float
    review_required: bool
    reason: str

    def as_dict(self) -> dict[str, object]:
        return {
            "selected_text": self.selected_text,
            "agreement": self.agreement,
            "review_required": self.review_required,
            "reason": self.reason,
            "candidates": [
                {"text": item.text, "confidence": item.confidence,
                 "source_module": item.source_module, "frame_ref": item.frame_ref}
                for item in self.candidates
            ],
            "algorithm": "exact_normalized_hypothesis_ranking_v1",
        }


def normalize_plate_text(value: str) -> str:
    """Normalize whitespace/dash variants only; do not transliterate or guess glyphs."""
    normalized = value.strip().replace("–", "-").replace("—", "-").replace("−", "-")
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized


def fuse_ocr_hypotheses(
    hypotheses: Sequence[OcrHypothesis],
    *,
    minimum_confidence: float = 0.75,
    minimum_agreement: float = 0.67,
) -> FusionResult:
    """Rank observed strings; require cross-module agreement or send to review."""
    if not 0 <= minimum_confidence <= 1 or not 0 <= minimum_agreement <= 1:
        raise ValueError("Fusion thresholds must be between 0 and 1.")
    if not hypotheses:
        return FusionResult((), None, 0.0, True, "no_ocr_candidates")
    normalized = [(normalize_plate_text(item.text), item) for item in hypotheses]
    if any(not text for text, _ in normalized):
        raise RecognitionLogicError("Normalized OCR candidate must not be empty.")
    groups: dict[str, list[OcrHypothesis]] = {}
    for text, item in normalized:
        groups.setdefault(text, []).append(item)
    ranked = sorted(
        groups.items(),
        key=lambda entry: (
            len({item.source_module for item in entry[1]}),
            sum(item.confidence for item in entry[1]) / len(entry[1]),
            len(entry[1]),
            entry[0],
        ),
        reverse=True,
    )
    top_text, top_items = ranked[0]
    independent_sources = len({item.source_module for item in top_items})
    agreement = independent_sources / max(1, len({item.source_module for _, item in normalized}))
    mean_confidence = sum(item.confidence for item in top_items) / len(top_items)
    all_candidates = tuple(
        item for _, items in ranked for item in sorted(items, key=lambda x: x.confidence, reverse=True)
    )
    review = (
        mean_confidence < minimum_confidence
        or agreement < minimum_agreement
        or len(ranked) > 1
    )
    reason = "candidate_disagreement" if len(ranked) > 1 else (
        "low_confidence" if mean_confidence < minimum_confidence else (
            "insufficient_independent_agreement" if agreement < minimum_agreement else "consensus"
        )
    )
    return FusionResult(all_candidates, top_text, round(agreement, 4), review, reason)


@dataclass(frozen=True, slots=True)
class TemporalConsensus:
    selected_text: str | None
    observations: int
    supporting_observations: int
    agreement: float
    review_required: bool
    reason: str


def combine_temporal_observations(
    hypotheses: Sequence[OcrHypothesis],
    *,
    minimum_observations: int = 2,
    minimum_agreement: float = 0.7,
    minimum_confidence: float = 0.75,
) -> TemporalConsensus:
    """Vote over frame observations; preserve frame evidence and abstain on weak consensus."""
    if minimum_observations < 1 or not 0 <= minimum_agreement <= 1:
        raise ValueError("Temporal limits are invalid.")
    if not hypotheses:
        return TemporalConsensus(None, 0, 0, 0.0, True, "no_frame_observations")
    normalized = [normalize_plate_text(item.text) for item in hypotheses]
    counts = Counter(normalized)
    winner, votes = sorted(counts.items(), key=lambda pair: (pair[1], pair[0]), reverse=True)[0]
    agreement = votes / len(normalized)
    winning_confidence = sum(
        item.confidence for item, text in zip(hypotheses, normalized, strict=True) if text == winner
    ) / votes
    review = (
        len(hypotheses) < minimum_observations
        or agreement < minimum_agreement
        or winning_confidence < minimum_confidence
        or len(counts) > 1
    )
    reason = "frame_disagreement" if len(counts) > 1 else (
        "insufficient_frames" if len(hypotheses) < minimum_observations else (
            "low_confidence" if winning_confidence < minimum_confidence else "temporal_consensus"
        )
    )
    return TemporalConsensus(winner, len(hypotheses), votes, round(agreement, 4), review, reason)


class DecisionStatus(StrEnum):
    ACCEPTED = "accepted"
    NEED_REVIEW = "need_review"
    REJECTED = "rejected"
    PARTIAL = "partial"


@dataclass(frozen=True, slots=True)
class FinalDecision:
    status: DecisionStatus
    plate_text: str | None
    confidence: float | None
    reasons: tuple[str, ...]
    policy_version: str


def decide_recognition(
    *,
    plate_text: str | None,
    confidence: float | None,
    quality: float | None,
    validation_status: str,
    upstream_statuses: Sequence[str],
    review_required: bool = False,
    confidence_calibrated: bool = False,
    acceptance_threshold: float = 0.95,
    minimum_quality: float = 0.70,
    policy_version: str = "conservative-v1",
) -> FinalDecision:
    """Fail closed: accept only complete successful evidence and calibrated inputs.

    Raw model scores are not probabilities. Callers must explicitly set
    confidence_calibrated only when a calibration artifact/version has been
    validated for the deployed model and data domain.
    """
    if not 0 <= acceptance_threshold <= 1 or not 0 <= minimum_quality <= 1:
        raise ValueError("Decision thresholds must be between 0 and 1.")
    reasons: list[str] = []
    if not plate_text:
        reasons.append("missing_plate_text")
    if confidence is None or not math.isfinite(confidence) or not 0 <= confidence <= 1:
        reasons.append("missing_or_invalid_confidence")
    if quality is None or not math.isfinite(quality) or not 0 <= quality <= 1:
        reasons.append("missing_or_invalid_quality")
    if validation_status != "accepted":
        reasons.append(f"validation_{validation_status}")
    incomplete = [status for status in upstream_statuses if status != "completed"]
    if incomplete:
        reasons.append("upstream_incomplete")
    if not confidence_calibrated:
        reasons.append("confidence_not_calibrated")
    if confidence is not None and confidence < acceptance_threshold:
        reasons.append("below_acceptance_threshold")
    if quality is not None and quality < minimum_quality:
        reasons.append("quality_below_policy")
    if review_required:
        reasons.append("review_flagged_by_upstream")
    status = DecisionStatus.ACCEPTED if not reasons else DecisionStatus.NEED_REVIEW
    return FinalDecision(status, plate_text, confidence, tuple(reasons), policy_version)
