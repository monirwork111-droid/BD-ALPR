"""Transaction-owning service facade over the lower-level repositories."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from threading import RLock
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from bdalpr.backend.models import (
    AuditEvent,
    MediaAsset,
    ProcessingRun,
    ReviewDecision,
    StageExecution,
)
from bdalpr.backend.repositories import append_audit_event as append_audit_event_record
from bdalpr.backend.repositories import create_processing_run as create_processing_run_record
from bdalpr.backend.repositories import record_review_decision as record_review_decision_record
from bdalpr.backend.repositories import record_stage_execution as record_stage_execution_record
from bdalpr.backend.repositories import register_asset as register_asset_record

Result = TypeVar("Result")
_ASSET_REGISTRY_LOCK = RLock()


@contextmanager
def asset_registry_lock():
    """Serialize asset registration and explicit orphan cleanup within this process."""
    with _ASSET_REGISTRY_LOCK:
        yield


@dataclass(frozen=True)
class AssetMetadataSnapshot:
    """Minimal immutable metadata used by read-only storage reconciliation."""

    id: str
    sha256: str
    relative_path: str
    size_bytes: int
    media_type: str


class BackendService:
    """Own commit/rollback boundaries for application-facing data operations."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        if session_factory.kw.get("expire_on_commit", True):
            raise ValueError(
                "BackendService requires create_session_factory() with expire_on_commit=False."
            )
        self._session_factory = session_factory

    def _execute(self, operation: Callable[..., Result], **arguments: Any) -> Result:
        with self._session_factory.begin() as session:
            return operation(session, **arguments)

    def register_asset(
        self,
        *,
        sha256: str,
        relative_path: str,
        media_type: str,
        size_bytes: int,
        width: int | None = None,
        height: int | None = None,
        duration_ms: int | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> MediaAsset:
        def operation(session: Session) -> MediaAsset:
            existing = session.scalar(
                select(MediaAsset).where(MediaAsset.sha256 == sha256)
            )
            asset = register_asset_record(
                session,
                sha256=sha256,
                relative_path=relative_path,
                media_type=media_type,
                size_bytes=size_bytes,
                width=width,
                height=height,
                duration_ms=duration_ms,
                metadata=metadata,
            )
            if existing is None:
                append_audit_event_record(
                    session,
                    actor_id="local-user",
                    action="asset.registered",
                    target_type="media_asset",
                    target_id=str(asset.id),
                    details={"sha256": asset.sha256, "relative_path": asset.relative_path},
                )
            return asset

        with asset_registry_lock():
            return self._execute(operation)

    def create_processing_run(
        self,
        *,
        asset_id: UUID,
        pipeline_version: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> ProcessingRun:
        return self._execute(
            create_processing_run_record,
            asset_id=asset_id,
            pipeline_version=pipeline_version,
            metadata=metadata,
        )

    def record_stage_execution(
        self,
        *,
        run_id: UUID,
        stage_index: int,
        module_key: str,
        status: str,
        input_ref: str | None = None,
        output_ref: str | None = None,
        model_version: str | None = None,
        confidence: float | None = None,
        quality: float | None = None,
        processing_ms: int | None = None,
        warnings: Sequence[Mapping[str, Any]] | None = None,
        error: Mapping[str, Any] | None = None,
    ) -> StageExecution:
        return self._execute(
            record_stage_execution_record,
            run_id=run_id,
            stage_index=stage_index,
            module_key=module_key,
            status=status,
            input_ref=input_ref,
            output_ref=output_ref,
            model_version=model_version,
            confidence=confidence,
            quality=quality,
            processing_ms=processing_ms,
            warnings=warnings,
            error=error,
        )

    def record_review_decision(
        self,
        *,
        run_id: UUID,
        decision: str,
        reviewer_id: str,
        corrected_plate: str | None = None,
        comment: str | None = None,
    ) -> ReviewDecision:
        return self._execute(
            record_review_decision_record,
            run_id=run_id,
            decision=decision,
            reviewer_id=reviewer_id,
            corrected_plate=corrected_plate,
            comment=comment,
        )

    def record_review_decision_with_audit(
        self,
        *,
        run_id: UUID,
        decision: str,
        reviewer_id: str,
        corrected_plate: str | None = None,
        comment: str | None = None,
    ) -> tuple[ReviewDecision, AuditEvent]:
        """Commit a review decision and its audit event atomically."""

        def operation(session: Session) -> tuple[ReviewDecision, AuditEvent]:
            review = record_review_decision_record(
                session,
                run_id=run_id,
                decision=decision,
                reviewer_id=reviewer_id,
                corrected_plate=corrected_plate,
                comment=comment,
            )
            event = append_audit_event_record(
                session,
                actor_id="local-user",
                action=f"review.{decision}",
                target_type="processing_run",
                target_id=str(run_id),
                details={"review_id": str(review.id), "reviewer_id": reviewer_id},
            )
            return review, event

        return self._execute(operation)

    def list_asset_metadata(self) -> tuple[AssetMetadataSnapshot, ...]:
        """Read asset metadata without mutating or committing database state."""
        with self._session_factory() as session:
            records = session.scalars(
                select(MediaAsset).order_by(MediaAsset.relative_path)
            ).all()
            return tuple(
                AssetMetadataSnapshot(
                    id=str(record.id),
                    sha256=record.sha256,
                    relative_path=record.relative_path,
                    size_bytes=record.size_bytes,
                    media_type=record.media_type,
                )
                for record in records
            )

    def append_audit_event(
        self,
        *,
        actor_id: str,
        action: str,
        target_type: str,
        target_id: str,
        details: Mapping[str, Any] | None = None,
    ) -> AuditEvent:
        return self._execute(
            append_audit_event_record,
            actor_id=actor_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details,
        )
