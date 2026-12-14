"""Transaction-scoped repository operations for core BD-ALPR records."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import PureWindowsPath
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from bdalpr.backend.models import (
    AuditEvent,
    MediaAsset,
    ProcessingRun,
    ReviewDecision,
    StageExecution,
)
from bdalpr.pipeline.visualization import (
    VisualizationValidationError,
    validate_stage_visualization,
)


class RepositoryError(ValueError):
    """Base exception for rejected repository operations."""


class AssetValidationError(RepositoryError):
    """Raised when source asset metadata or a relative path is unsafe."""


class AssetConflictError(RepositoryError):
    """Raised when a hash or storage path is already assigned to other content."""


class RecordNotFoundError(RepositoryError):
    """Raised when a referenced database record does not exist."""


_PIPELINE_STAGE_KEYS = (
    "vehicle_detection",
    "vehicle_tracking",
    "plate_detection",
    "plate_corner_detection",
    "plate_rectification",
    "image_quality",
    "image_enhancement",
    "character_detection",
    "bangla_ocr",
    "digit_ocr",
    "ocr_fusion",
    "bangladesh_plate_validation",
    "temporal_recognition",
    "final_decision",
)

_STAGE_STATUSES = {
    "pending",
    "running",
    "completed",
    "failed",
    "skipped",
    "review_required",
    "not_implemented",
}
_REVIEW_DECISIONS = {"approve", "correct", "reject", "need_review"}
_WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}
_SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")


def _validate_visualization_asset(
    session: Session,
    *,
    run_id: UUID,
    data: Mapping[str, Any],
    status: str,
) -> None:
    """Require visual evidence to reference a hash-matched image linked to this run."""
    try:
        visualization = validate_stage_visualization(data, status)
    except VisualizationValidationError as exc:
        raise RepositoryError(str(exc)) from exc
    if visualization is None:
        return
    asset = session.get(MediaAsset, UUID(visualization.image_asset_id))
    if asset is None:
        raise RecordNotFoundError("Stage visualization image asset was not found.")
    if not asset.media_type.startswith("image/"):
        raise RepositoryError("Stage visualization must reference a registered image asset.")
    if asset.sha256 != visualization.image_sha256:
        raise AssetConflictError("Stage visualization image SHA-256 does not match the registered asset.")
    run = session.get(ProcessingRun, run_id)
    if run is None:
        raise RecordNotFoundError("Processing run was not found.")
    source_id = str(run.asset_id)
    metadata = asset.metadata_json if isinstance(asset.metadata_json, Mapping) else {}
    linked_sources: set[str] = set()
    direct_source = metadata.get("source_asset_id")
    if isinstance(direct_source, str):
        linked_sources.add(direct_source)
    source_ids = metadata.get("source_asset_ids", [])
    if isinstance(source_ids, Sequence) and not isinstance(source_ids, (str, bytes)):
        linked_sources.update(value for value in source_ids if isinstance(value, str))
    derivations = metadata.get("derivations", [])
    if isinstance(derivations, Sequence) and not isinstance(derivations, (str, bytes)):
        linked_sources.update(
            item["source_asset_id"]
            for item in derivations
            if isinstance(item, Mapping) and isinstance(item.get("source_asset_id"), str)
        )
    if asset.id != run.asset_id and source_id not in linked_sources:
        raise RepositoryError(
            "Stage visualization image asset is not provenance-linked to this processing run."
        )


def normalize_relative_asset_path(value: str) -> str:
    """Normalize a storage reference and reject absolute or traversal paths."""
    if not isinstance(value, str):
        raise AssetValidationError("Asset path must be text.")

    normalized = value.strip().replace("\\", "/")
    if (
        not normalized
        or normalized.startswith("/")
        or PureWindowsPath(normalized).drive
        or ":" in normalized
        or "\x00" in normalized
        or any(ord(character) < 32 for character in normalized)
    ):
        raise AssetValidationError("Asset path must be a safe relative path.")

    segments = normalized.split("/")
    if any(segment in {"", ".", ".."} for segment in segments):
        raise AssetValidationError("Asset path cannot contain empty or traversal segments.")
    for segment in segments:
        if segment != segment.rstrip(" ."):
            raise AssetValidationError("Asset path segments cannot end with dots or spaces.")
        windows_stem = segment.split(".", maxsplit=1)[0].rstrip(" .").upper()
        if windows_stem in _WINDOWS_RESERVED_NAMES:
            raise AssetValidationError("Asset path contains a reserved Windows device name.")
    return "/".join(segments)


def register_asset(
    session: Session,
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
    """Register an asset idempotently; caller controls commit/rollback."""
    if not isinstance(sha256, str) or _SHA256_PATTERN.fullmatch(sha256) is None:
        raise AssetValidationError("SHA-256 must be 64 lowercase hexadecimal characters.")
    safe_path = normalize_relative_asset_path(relative_path)
    if len(safe_path) > 1024:
        raise AssetValidationError("Asset path exceeds 1024 characters.")
    if not isinstance(media_type, str) or not media_type.strip() or len(media_type.strip()) > 128:
        raise AssetValidationError("Media type must contain 1–128 characters.")
    if type(size_bytes) is not int or size_bytes < 0:
        raise AssetValidationError("Asset size must be a non-negative integer.")
    if width is not None and (type(width) is not int or width <= 0):
        raise AssetValidationError("Width must be a positive integer when provided.")
    if height is not None and (type(height) is not int or height <= 0):
        raise AssetValidationError("Height must be a positive integer when provided.")
    if duration_ms is not None and (type(duration_ms) is not int or duration_ms < 0):
        raise AssetValidationError("Duration must be a non-negative integer when provided.")
    if metadata is not None and not isinstance(metadata, Mapping):
        raise AssetValidationError("Asset metadata must be an object.")

    existing_hash = session.scalar(
        select(MediaAsset).where(MediaAsset.sha256 == sha256)
    )
    if existing_hash is not None:
        if existing_hash.relative_path == safe_path:
            return existing_hash
        raise AssetConflictError("This SHA-256 is already registered at another path.")

    existing_path = session.scalar(
        select(MediaAsset).where(MediaAsset.relative_path == safe_path)
    )
    if existing_path is not None:
        raise AssetConflictError("This relative path is already assigned to another asset.")

    asset = MediaAsset(
        sha256=sha256,
        relative_path=safe_path,
        media_type=media_type.strip(),
        size_bytes=size_bytes,
        width=width,
        height=height,
        duration_ms=duration_ms,
        metadata_json=dict(metadata or {}),
    )
    session.add(asset)
    session.flush()
    return asset


def create_processing_run(
    session: Session,
    *,
    asset_id: UUID,
    pipeline_version: str,
    metadata: Mapping[str, Any] | None = None,
) -> ProcessingRun:
    """Create a queued processing run without committing the caller's transaction."""
    if session.get(MediaAsset, asset_id) is None:
        raise RecordNotFoundError("Source asset was not found.")
    if (
        not isinstance(pipeline_version, str)
        or not pipeline_version.strip()
        or len(pipeline_version.strip()) > 128
    ):
        raise RepositoryError("Pipeline version must contain 1–128 characters.")
    if metadata is not None and not isinstance(metadata, Mapping):
        raise RepositoryError("Run metadata must be an object.")

    run = ProcessingRun(
        asset_id=asset_id,
        status="queued",
        pipeline_version=pipeline_version.strip(),
        metadata_json=dict(metadata or {}),
    )
    session.add(run)
    session.flush()
    return run


def record_stage_execution(
    session: Session,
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
    """Record an independently inspectable stage result."""
    if session.get(ProcessingRun, run_id) is None:
        raise RecordNotFoundError("Processing run was not found.")
    if type(stage_index) is not int or stage_index < 0:
        raise RepositoryError("Stage index must be a non-negative integer.")
    if not isinstance(module_key, str) or not module_key.strip() or len(module_key.strip()) > 64:
        raise RepositoryError("Module key must contain 1–64 characters.")
    if not isinstance(status, str) or status not in _STAGE_STATUSES:
        raise RepositoryError("Stage status is not supported.")
    for metric_name, metric_value in (("confidence", confidence), ("quality", quality)):
        if metric_value is not None and (
            isinstance(metric_value, bool)
            or not isinstance(metric_value, (int, float, Decimal))
            or not 0 <= metric_value <= 1
        ):
            raise RepositoryError(f"{metric_name} must be a number between 0 and 1.")
    for reference_name, reference_value in (("input_ref", input_ref), ("output_ref", output_ref)):
        if reference_value is not None and (
            not isinstance(reference_value, str) or len(reference_value) > 1024
        ):
            raise RepositoryError(f"{reference_name} must be text up to 1024 characters.")
    if model_version is not None and (
        not isinstance(model_version, str) or len(model_version) > 128
    ):
        raise RepositoryError("Model version must be text up to 128 characters.")
    if processing_ms is not None and (type(processing_ms) is not int or processing_ms < 0):
        raise RepositoryError("Processing duration must be a non-negative integer.")
    if warnings is not None and not all(isinstance(item, Mapping) for item in warnings):
        raise RepositoryError("Stage warnings must be a list of objects.")
    if error is not None and not isinstance(error, Mapping):
        raise RepositoryError("Stage error must be an object.")
    if data is not None and not isinstance(data, Mapping):
        raise RepositoryError("Stage data must be an object.")
    _validate_visualization_asset(
        session, run_id=run_id, data=data or {}, status=status
    )
    if metrics is not None and not isinstance(metrics, Mapping):
        raise RepositoryError("Stage metrics must be an object.")
    try:
        serialized = json.dumps(
            {"data": dict(data or {}), "metrics": dict(metrics or {})},
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
    except (TypeError, ValueError) as exc:
        raise RepositoryError("Stage data and metrics must contain finite JSON values.") from exc
    if len(serialized.encode("utf-8")) > 512 * 1024:
        raise RepositoryError("Stage data and metrics must not exceed 512 KiB.")

    stage = StageExecution(
        run_id=run_id,
        stage_index=stage_index,
        module_key=module_key.strip(),
        status=status,
        input_ref=input_ref,
        output_ref=output_ref,
        model_version=model_version,
        confidence=confidence,
        quality=quality,
        processing_ms=processing_ms,
        warnings_json=[dict(item) for item in (warnings or ())],
        error_json=dict(error) if error is not None else None,
        data_json=dict(data or {}),
        metrics_json=dict(metrics or {}),
    )
    session.add(stage)
    session.flush()
    return stage



def persist_pipeline_report(
    session: Session,
    *,
    run_id: UUID,
    stages: Sequence[Mapping[str, Any]],
) -> ProcessingRun:
    """Persist all fourteen ordered stage results and finalize the run atomically."""
    run = session.scalar(
        select(ProcessingRun).where(ProcessingRun.id == run_id).with_for_update()
    )
    if run is None:
        raise RecordNotFoundError("Processing run was not found.")
    if run.status not in {"queued", "running"}:
        raise RepositoryError("Only queued or running processing runs can be finalized.")
    if session.scalar(
        select(StageExecution.id).where(StageExecution.run_id == run_id).limit(1)
    ) is not None:
        raise RepositoryError("A processing report has already been persisted for this run.")
    if not isinstance(stages, Sequence) or isinstance(stages, (str, bytes)):
        raise RepositoryError("Pipeline stages must be a sequence of objects.")
    if len(stages) != 14 or not all(isinstance(item, Mapping) for item in stages):
        raise RepositoryError("A complete pipeline report must contain exactly 14 stage objects.")

    ordered = sorted(
        stages,
        key=lambda item: item.get("stage_index")
        if type(item.get("stage_index")) is int
        else -1,
    )
    expected_indices = list(range(14))
    indices = [item.get("stage_index") for item in ordered]
    keys = [item.get("module_key") for item in ordered]
    if (
        not all(type(index) is int for index in indices)
        or indices != expected_indices
        or tuple(keys) != _PIPELINE_STAGE_KEYS
    ):
        raise RepositoryError(
            "Pipeline stages must match the canonical 14-module order and indices 0 through 13."
        )

    allowed_statuses = {
        "completed",
        "failed",
        "skipped",
        "review_required",
        "not_implemented",
    }
    statuses: list[str] = []
    for item in ordered:
        stage_index = item.get("stage_index")
        module_key = item.get("module_key")
        stage_status = item.get("status")
        if not isinstance(module_key, str) or not module_key.strip() or len(module_key) > 64:
            raise RepositoryError("Pipeline stage module_key must contain 1–64 characters.")
        if not isinstance(stage_status, str) or stage_status not in allowed_statuses:
            raise RepositoryError("Final pipeline reports cannot contain pending or running stages.")
        statuses.append(stage_status)

        confidence = item.get("confidence")
        quality = item.get("quality")
        for metric_name, metric_value in (("confidence", confidence), ("quality", quality)):
            if metric_value is not None and (
                isinstance(metric_value, bool)
                or not isinstance(metric_value, (int, float, Decimal))
                or not 0 <= metric_value <= 1
            ):
                raise RepositoryError(f"{metric_name} must be a number between 0 and 1.")

        processing_ms = item.get("processing_ms")
        if processing_ms is not None and (type(processing_ms) is not int or processing_ms < 0):
            raise RepositoryError("processing_ms must be a non-negative integer.")
        for field_name, maximum in (
            ("input_ref", 1024),
            ("output_ref", 1024),
            ("model_version", 128),
        ):
            value = item.get(field_name)
            if value is not None and (not isinstance(value, str) or len(value) > maximum):
                raise RepositoryError(f"{field_name} must be text up to {maximum} characters.")

        warnings = item.get("warnings", [])
        error = item.get("error")
        data = item.get("data", {})
        metrics = item.get("metrics", {})
        if not isinstance(warnings, Sequence) or isinstance(warnings, (str, bytes)):
            raise RepositoryError("Stage warnings must be a list.")
        if not all(isinstance(value, str) for value in warnings):
            raise RepositoryError("Stage warnings must contain text values.")
        if error is not None and not isinstance(error, Mapping):
            raise RepositoryError("Stage error must be an object.")
        if not isinstance(data, Mapping) or not isinstance(metrics, Mapping):
            raise RepositoryError("Stage data and metrics must be objects.")
        _validate_visualization_asset(
            session, run_id=run_id, data=data, status=stage_status
        )
        try:
            payload_json = json.dumps(
                {
                    "data": dict(data),
                    "metrics": dict(metrics),
                    "warnings": list(warnings),
                    "error": dict(error) if error else None,
                },
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )
        except (TypeError, ValueError) as exc:
            raise RepositoryError("Stage payload must contain finite JSON-compatible values.") from exc
        if len(payload_json.encode("utf-8")) > 512 * 1024:
            raise RepositoryError("Each stage payload must not exceed 512 KiB.")

        session.add(
            StageExecution(
                run_id=run_id,
                stage_index=stage_index,
                module_key=module_key.strip(),
                status=stage_status,
                input_ref=item.get("input_ref"),
                output_ref=item.get("output_ref"),
                model_version=item.get("model_version"),
                confidence=confidence,
                quality=quality,
                processing_ms=processing_ms,
                warnings_json=[{"message": warning} for warning in warnings],
                error_json=dict(error) if error is not None else None,
                data_json=dict(data),
                metrics_json=dict(metrics),
            )
        )

    if all(value == "completed" for value in statuses):
        run_status = "completed"
    elif "review_required" in statuses:
        run_status = "review_required"
    elif "failed" in statuses:
        run_status = "failed"
    else:
        run_status = "not_implemented"

    now = datetime.now(UTC)
    run.status = run_status
    run.started_at = run.started_at or now
    run.finished_at = now
    session.flush()
    return run


def record_review_decision(
    session: Session,
    *,
    run_id: UUID,
    decision: str,
    reviewer_id: str,
    corrected_plate: str | None = None,
    comment: str | None = None,
) -> ReviewDecision:
    """Record a human review decision; a correction must include the corrected plate."""
    if session.get(ProcessingRun, run_id) is None:
        raise RecordNotFoundError("Processing run was not found.")
    if not isinstance(decision, str) or decision not in _REVIEW_DECISIONS:
        raise RepositoryError("Review decision is not supported.")
    if (
        not isinstance(reviewer_id, str)
        or not reviewer_id.strip()
        or len(reviewer_id.strip()) > 128
    ):
        raise RepositoryError("Reviewer identity must contain 1–128 characters.")
    if decision == "correct" and (
        not isinstance(corrected_plate, str) or not corrected_plate.strip()
    ):
        raise RepositoryError("A corrected plate is required for a correction decision.")

    if corrected_plate is not None and (
        not isinstance(corrected_plate, str)
        or not corrected_plate.strip()
        or len(corrected_plate.strip()) > 64
    ):
        raise RepositoryError("Corrected plate must contain 1–64 non-space characters.")
    if comment is not None and not isinstance(comment, str):
        raise RepositoryError("Review comment must be text.")

    review = ReviewDecision(
        run_id=run_id,
        decision=decision,
        reviewer_id=reviewer_id.strip(),
        corrected_plate=corrected_plate.strip() if corrected_plate else None,
        comment=comment,
    )
    session.add(review)
    session.flush()
    return review


def append_audit_event(
    session: Session,
    *,
    actor_id: str,
    action: str,
    target_type: str,
    target_id: str,
    details: Mapping[str, Any] | None = None,
) -> AuditEvent:
    """Append an audit event; update/delete APIs are intentionally not provided."""
    for field_name, value in (
        ("actor_id", actor_id),
        ("action", action),
        ("target_type", target_type),
        ("target_id", target_id),
    ):
        maximum_length = {
            "actor_id": 128,
            "action": 128,
            "target_type": 64,
            "target_id": 128,
        }[field_name]
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value.strip()) > maximum_length
        ):
            raise RepositoryError(
                f"{field_name} must contain 1–{maximum_length} characters."
            )
    if details is not None and not isinstance(details, Mapping):
        raise RepositoryError("Audit details must be an object.")

    event = AuditEvent(
        actor_id=actor_id.strip(),
        action=action.strip(),
        target_type=target_type.strip(),
        target_id=target_id.strip(),
        details_json=dict(details or {}),
    )
    session.add(event)
    session.flush()
    return event
