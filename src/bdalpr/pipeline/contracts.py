"""Typed, immutable contracts for inspectable pipeline stage execution."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from math import isfinite
from typing import Any

from bdalpr.pipeline.visualization import validate_stage_visualization


class StageStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    REVIEW_REQUIRED = "review_required"
    NOT_IMPLEMENTED = "not_implemented"


@dataclass(frozen=True, slots=True)
class StageDefinition:
    key: str
    name: str
    index: int
    dependencies: tuple[str, ...] = ()
    description: str = ""

    def __post_init__(self) -> None:
        if not self.key or not self.key.replace("_", "").isalnum():
            raise ValueError("Stage key must be a non-empty snake_case identifier.")
        if not self.name.strip():
            raise ValueError("Stage name must not be empty.")
        if self.index < 0:
            raise ValueError("Stage index must be non-negative.")
        if self.key in self.dependencies:
            raise ValueError("A stage cannot depend on itself.")
        if len(set(self.dependencies)) != len(self.dependencies):
            raise ValueError("Stage dependencies must be unique.")


@dataclass(frozen=True, slots=True)
class PipelineContext:
    asset_ref: str
    metadata: Mapping[str, Any] = field(default_factory=dict)
    correlation_id: str | None = None

    def __post_init__(self) -> None:
        if not self.asset_ref.strip():
            raise ValueError("asset_ref must not be empty.")


@dataclass(frozen=True, slots=True)
class StageResult:
    stage_key: str
    status: StageStatus
    input_ref: str | None = None
    output_ref: str | None = None
    confidence: float | None = None
    quality: float | None = None
    model_version: str | None = None
    processing_ms: int | None = None
    metrics: Mapping[str, float | int | str] = field(default_factory=dict)
    data: Mapping[str, Any] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()
    error_code: str | None = None
    error_message: str | None = None

    def __post_init__(self) -> None:
        if not self.stage_key:
            raise ValueError("stage_key must not be empty.")
        for name, value in (("confidence", self.confidence), ("quality", self.quality)):
            if value is not None and (not isfinite(value) or not 0 <= value <= 1):
                raise ValueError(f"{name} must be a finite value between 0 and 1.")
        if self.processing_ms is not None and self.processing_ms < 0:
            raise ValueError("processing_ms must be non-negative.")
        if self.status is StageStatus.COMPLETED and self.error_code:
            raise ValueError("A completed stage cannot contain an error_code.")
        if self.status is StageStatus.FAILED and not self.error_code:
            raise ValueError("A failed stage must contain an error_code.")
        if self.status is StageStatus.NOT_IMPLEMENTED and self.error_code != "not_implemented":
            raise ValueError("An unimplemented stage must use error_code='not_implemented'.")
        validate_stage_visualization(self.data, self.status.value)


@dataclass(frozen=True, slots=True)
class PipelineReport:
    asset_ref: str
    results: tuple[StageResult, ...]
    status: StageStatus

    @property
    def by_stage(self) -> dict[str, StageResult]:
        return {result.stage_key: result for result in self.results}

    @property
    def completed_count(self) -> int:
        return sum(result.status is StageStatus.COMPLETED for result in self.results)

    @property
    def not_implemented_count(self) -> int:
        return sum(result.status is StageStatus.NOT_IMPLEMENTED for result in self.results)
