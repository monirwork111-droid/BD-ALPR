"""Transaction-owning service facade over the lower-level repositories."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from sqlalchemy.orm import Session, sessionmaker

from bdalpr.backend.models import AuditEvent, MediaAsset, ProcessingRun, ReviewDecision, StageExecution
from bdalpr.backend.repositories import (
    append_audit_event as append_audit_event_record,
    create_processing_run as create_processing_run_record,
    record_review_decision as record_review_decision_record,
    record_stage_execution as record_stage_execution_record,
    register_asset as register_asset_record,
)


Result = TypeVar("Result")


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

    def register_asset(self, **arguments: Any) -> MediaAsset:
        return self._execute(register_asset_record, **arguments)

    def create_processing_run(self, **arguments: Any) -> ProcessingRun:
        return self._execute(create_processing_run_record, **arguments)

    def record_stage_execution(self, **arguments: Any) -> StageExecution:
        return self._execute(record_stage_execution_record, **arguments)

    def record_review_decision(self, **arguments: Any) -> ReviewDecision:
        return self._execute(record_review_decision_record, **arguments)

    def append_audit_event(self, **arguments: Any) -> AuditEvent:
        return self._execute(append_audit_event_record, **arguments)
