"""Initial relational schema for source assets and processing evidence."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base metadata for versioned application tables."""


class MediaAsset(Base):
    """Immutable source-media metadata; binary content stays in managed file storage."""

    __tablename__ = "media_assets"
    __table_args__ = (
        CheckConstraint("length(sha256) = 64", name="ck_media_assets_sha256_length"),
        CheckConstraint("size_bytes >= 0", name="ck_media_assets_size_nonnegative"),
        CheckConstraint("width IS NULL OR width > 0", name="ck_media_assets_width_positive"),
        CheckConstraint("height IS NULL OR height > 0", name="ck_media_assets_height_positive"),
        CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0",
            name="ck_media_assets_duration_nonnegative",
        ),
        UniqueConstraint("relative_path", name="uq_media_assets_relative_path"),
        Index("ix_media_assets_created_at", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    relative_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    media_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    width: Mapped[int | None] = mapped_column(nullable=True)
    height: Mapped[int | None] = mapped_column(nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ProcessingRun(Base):
    """One end-to-end pipeline attempt against a preserved source asset."""

    __tablename__ = "processing_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed', 'review_required', 'not_implemented', 'cancelled')",
            name="ck_processing_runs_status",
        ),
        Index("ix_processing_runs_asset_created", "asset_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    asset_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("media_assets.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    pipeline_version: Mapped[str] = mapped_column(String(128), nullable=False)
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    error_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StageExecution(Base):
    """Inspectable result and provenance for one independently executed AI stage."""

    __tablename__ = "stage_executions"
    __table_args__ = (
        CheckConstraint("stage_index >= 0", name="ck_stage_executions_index_nonnegative"),
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed', 'skipped', 'review_required', 'not_implemented')",
            name="ck_stage_executions_status",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_stage_executions_confidence_range",
        ),
        CheckConstraint(
            "quality IS NULL OR (quality >= 0 AND quality <= 1)",
            name="ck_stage_executions_quality_range",
        ),
        CheckConstraint(
            "processing_ms IS NULL OR processing_ms >= 0",
            name="ck_stage_executions_duration_nonnegative",
        ),
        UniqueConstraint("run_id", "stage_index", name="uq_stage_executions_run_index"),
        Index("ix_stage_executions_run_module", "run_id", "module_key"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("processing_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    stage_index: Mapped[int] = mapped_column(nullable=False)
    module_key: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    input_ref: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    output_ref: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(6, 5), nullable=True)
    quality: Mapped[Decimal | None] = mapped_column(Numeric(6, 5), nullable=True)
    processing_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    warnings_json: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False, default=list)
    error_json: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    data_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    metrics_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ReviewDecision(Base):
    """Human decision attached to a processing run."""

    __tablename__ = "review_decisions"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('approve', 'correct', 'reject', 'need_review')",
            name="ck_review_decisions_value",
        ),
        CheckConstraint(
            "decision != 'correct' OR corrected_plate IS NOT NULL",
            name="ck_review_decisions_correction_required",
        ),
        Index("ix_review_decisions_run_created", "run_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("processing_runs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewer_id: Mapped[str] = mapped_column(String(128), nullable=False)
    corrected_plate: Mapped[str | None] = mapped_column(String(64), nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AuditEvent(Base):
    """Append-oriented audit record for security-sensitive and workflow actions."""

    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_created_at", "created_at"),
        Index("ix_audit_events_target", "target_type", "target_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[str] = mapped_column(String(128), nullable=False)
    details_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ModelLicenseReview(Base):
    """Version-specific license evidence and append-audited approval state."""

    __tablename__ = "model_license_reviews"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_model_license_reviews_status",
        ),
        CheckConstraint("length(evidence_sha256) = 64", name="ck_model_license_reviews_evidence_sha256"),
        UniqueConstraint("package_id", "version", name="uq_model_license_reviews_package_version"),
        Index("ix_model_license_reviews_status", "status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    package_id: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[str] = mapped_column(String(128), nullable=False)
    license_id: Mapped[str] = mapped_column(String(128), nullable=False)
    license_name: Mapped[str] = mapped_column(String(256), nullable=False)
    license_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    rights_summary: Mapped[str] = mapped_column(Text, nullable=False)
    commercial_use_allowed: Mapped[bool] = mapped_column(nullable=False)
    redistribution_allowed: Mapped[bool] = mapped_column(nullable=False)
    attribution_required: Mapped[bool] = mapped_column(nullable=False)
    evidence_reference: Mapped[str] = mapped_column(String(2048), nullable=False)
    evidence_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    submitted_by: Mapped[str] = mapped_column(String(128), nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
