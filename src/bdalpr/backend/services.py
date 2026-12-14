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
from bdalpr.backend.repositories import (
    RecordNotFoundError,
    append_audit_event as append_audit_event_record,
    create_processing_run as create_processing_run_record,
    persist_pipeline_report as persist_pipeline_report_record,
    record_review_decision as record_review_decision_record,
    record_stage_execution as record_stage_execution_record,
    register_asset as register_asset_record,
)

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


@dataclass(frozen=True)
class ProcessingRunDetail:
    """Run, source asset and ordered stage evidence loaded from one read session."""

    run: ProcessingRun
    asset: MediaAsset
    stages: tuple[StageExecution, ...]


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
            metadata_to_store = dict(metadata or {})
            derived_occurrence = None
            if metadata_to_store.get("asset_kind") == "derived_video_frame":
                source_id = metadata_to_store.get("source_asset_id")
                frame_index = metadata_to_store.get("frame_index")
                timestamp_ms = metadata_to_store.get("timestamp_ms")
                if (
                    not isinstance(source_id, str)
                    or not source_id
                    or type(frame_index) is not int
                    or frame_index < 0
                    or (
                        timestamp_ms is not None
                        and (type(timestamp_ms) is not int or timestamp_ms < 0)
                    )
                ):
                    raise ValueError("Derived video-frame provenance is invalid.")
                derived_occurrence = {
                    "source_asset_id": source_id,
                    "frame_index": frame_index,
                    "timestamp_ms": timestamp_ms,
                    "sampling": metadata_to_store.get("sampling", {}),
                }
                if existing is None:
                    metadata_to_store["source_asset_ids"] = [source_id]
                    metadata_to_store["derivations"] = [derived_occurrence]
                else:
                    merged_metadata = dict(existing.metadata_json or {})
                    derivations = list(merged_metadata.get("derivations", []))
                    if derived_occurrence not in derivations:
                        derivations.append(derived_occurrence)
                    source_ids = set(merged_metadata.get("source_asset_ids", []))
                    source_ids.add(source_id)
                    merged_metadata.update(
                        {
                            "source_asset_ids": sorted(source_ids),
                            "derivations": derivations,
                        }
                    )
                    metadata_to_store = merged_metadata

            asset = register_asset_record(
                session,
                sha256=sha256,
                relative_path=relative_path,
                media_type=media_type,
                size_bytes=size_bytes,
                width=width,
                height=height,
                duration_ms=duration_ms,
                metadata=metadata_to_store,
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
            elif derived_occurrence is not None:
                if asset.metadata_json != metadata_to_store:
                    asset.metadata_json = metadata_to_store
                if len(metadata_to_store.get("derivations", [])) > len(
                    (existing.metadata_json or {}).get("derivations", [])
                ):
                    append_audit_event_record(
                        session,
                        actor_id="local-user",
                        action="asset.derived_frame_linked",
                        target_type="media_asset",
                        target_id=str(asset.id),
                        details=derived_occurrence,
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

    def persist_pipeline_report(
        self,
        *,
        run_id: UUID,
        stages: Sequence[Mapping[str, Any]],
        actor_id: str = "local-user",
    ) -> ProcessingRun:
        """Persist all stage outputs and the terminal run status in one transaction."""

        def operation(session: Session) -> ProcessingRun:
            run = persist_pipeline_report_record(
                session,
                run_id=run_id,
                stages=stages,
            )
            append_audit_event_record(
                session,
                actor_id=actor_id,
                action="pipeline.report_persisted",
                target_type="processing_run",
                target_id=str(run.id),
                details={"stage_count": len(stages), "status": run.status},
            )
            return run

        return self._execute(operation)

    def get_processing_run(self, run_id: UUID) -> ProcessingRunDetail:
        """Read one run with its source asset and ordered, inspectable stage outputs."""
        with self._session_factory() as session:
            run = session.get(ProcessingRun, run_id)
            if run is None:
                raise RecordNotFoundError("Processing run was not found.")
            asset = session.get(MediaAsset, run.asset_id)
            if asset is None:
                raise RecordNotFoundError("Source asset was not found.")
            stages = tuple(
                session.scalars(
                    select(StageExecution)
                    .where(StageExecution.run_id == run_id)
                    .order_by(StageExecution.stage_index)
                ).all()
            )
            return ProcessingRunDetail(run=run, asset=asset, stages=stages)

    def list_processing_runs(
        self,
        *,
        limit: int = 50,
    ) -> tuple[tuple[ProcessingRun, MediaAsset], ...]:
        """List recent runs with their source asset metadata."""
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer between 1 and 500.")
        with self._session_factory() as session:
            records = session.execute(
                select(ProcessingRun, MediaAsset)
                .join(MediaAsset, ProcessingRun.asset_id == MediaAsset.id)
                .order_by(ProcessingRun.created_at.desc(), ProcessingRun.id)
                .limit(limit)
            ).all()
            return tuple((run, asset) for run, asset in records)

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
        data: Mapping[str, Any] | None = None,
        metrics: Mapping[str, Any] | None = None,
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
            data=data,
            metrics=metrics,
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
