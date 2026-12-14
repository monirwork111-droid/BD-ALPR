"""Validated request models for local backend workflow endpoints."""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from bdalpr.pipeline.visualization import (
    VisualizationValidationError,
    validate_stage_visualization,
)


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AssetCreate(RequestModel):
    sha256: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    relative_path: str = Field(min_length=1, max_length=1024)
    media_type: str = Field(min_length=1, max_length=128)
    size_bytes: int = Field(ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProcessingRunCreate(RequestModel):
    asset_id: UUID
    pipeline_version: str = Field(min_length=1, max_length=128)
    metadata: dict[str, Any] = Field(default_factory=dict)


class StageExecutionCreate(RequestModel):
    stage_index: int = Field(ge=0, strict=True)
    module_key: str = Field(min_length=1, max_length=64)
    status: Literal["pending", "running", "completed", "failed", "skipped", "review_required", "not_implemented"]
    input_ref: str | None = Field(default=None, max_length=1024)
    output_ref: str | None = Field(default=None, max_length=1024)
    model_version: str | None = Field(default=None, max_length=128)
    confidence: float | None = Field(default=None, ge=0, le=1)
    quality: float | None = Field(default=None, ge=0, le=1)
    processing_ms: int | None = Field(default=None, ge=0)
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    error: dict[str, Any] | None = None
    data: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_visualization(self):
        try:
            validate_stage_visualization(self.data, self.status)
        except VisualizationValidationError as exc:
            raise ValueError(str(exc)) from exc
        return self


class PipelineStageResultCreate(RequestModel):
    stage_index: int = Field(ge=0, le=13, strict=True)
    module_key: str = Field(min_length=1, max_length=64)
    status: Literal["completed", "failed", "skipped", "review_required", "not_implemented"]
    input_ref: str | None = Field(default=None, max_length=1024)
    output_ref: str | None = Field(default=None, max_length=1024)
    model_version: str | None = Field(default=None, max_length=128)
    confidence: float | None = Field(default=None, ge=0, le=1)
    quality: float | None = Field(default=None, ge=0, le=1)
    processing_ms: int | None = Field(default=None, ge=0)
    warnings: list[str] = Field(default_factory=list)
    error: dict[str, Any] | None = None
    data: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_visualization(self):
        try:
            validate_stage_visualization(self.data, self.status)
        except VisualizationValidationError as exc:
            raise ValueError(str(exc)) from exc
        return self


class PipelineReportCreate(RequestModel):
    stages: list[PipelineStageResultCreate] = Field(min_length=14, max_length=14)


class ReviewDecisionCreate(RequestModel):
    decision: Literal["approve", "correct", "reject", "need_review"]
    reviewer_id: str = Field(min_length=1, max_length=128)
    corrected_plate: str | None = Field(default=None, min_length=1, max_length=64)
    comment: str | None = Field(default=None, max_length=10000)


class AuditEventCreate(RequestModel):
    action: str = Field(min_length=1, max_length=128)
    target_type: str = Field(min_length=1, max_length=64)
    target_id: str = Field(min_length=1, max_length=128)
    details: dict[str, Any] = Field(default_factory=dict)



class ModelActivationCreate(RequestModel):
    version: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class PublisherKeyInspect(RequestModel):
    publisher_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
    public_key_pem: str = Field(min_length=1, max_length=16384)


class PublisherKeyTrust(PublisherKeyInspect):
    expected_key_id: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    confirmed: bool


class AssetCleanupApproval(RequestModel):
    relative_path: str = Field(min_length=1, max_length=1024)
    expected_sha256: str = Field(
        min_length=64,
        max_length=64,
        pattern=r"^[0-9a-f]{64}$",
    )
    approved: bool
    reason: str = Field(min_length=10, max_length=1000)


class ModelLicenseEvidenceCreate(RequestModel):
    license_id: str = Field(min_length=1, max_length=128)
    license_name: str = Field(min_length=1, max_length=256)
    license_url: str = Field(min_length=8, max_length=2048, pattern=r"^https://")
    rights_summary: str = Field(min_length=20, max_length=10000)
    commercial_use_allowed: bool
    redistribution_allowed: bool
    attribution_required: bool
    evidence_reference: str = Field(min_length=1, max_length=2048)
    evidence_sha256: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    submitted_by: str = Field(min_length=1, max_length=128)


class ModelLicenseDecisionCreate(RequestModel):
    decision: Literal["approved", "rejected"]
    reviewer_id: str = Field(min_length=1, max_length=128)
    comment: str = Field(min_length=10, max_length=10000)
