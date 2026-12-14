import hashlib

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from bdalpr.backend.database import create_session_factory
from bdalpr.backend.models import AuditEvent, Base
from bdalpr.backend.services import BackendService
from bdalpr.storage.asset_store import AssetStorageError, AssetStore
from bdalpr.storage.cleanup import (
    AssetCleanupService,
    AssetHashMismatchError,
    AssetNotOrphanError,
    CleanupApprovalRequiredError,
)


def make_cleanup_service(tmp_path):
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    backend = BackendService(create_session_factory(engine))
    store = AssetStore(tmp_path / "assets")
    return engine, store, backend, AssetCleanupService(store, backend)


def test_cleanup_requires_explicit_approval_and_does_not_modify_file(tmp_path) -> None:
    engine, store, _backend, cleanup = make_cleanup_service(tmp_path)
    content = b"unregistered-file"
    stored = store.store_bytes("orphan/frame.jpg", content)
    try:
        with pytest.raises(CleanupApprovalRequiredError):
            cleanup.cleanup_orphan(
                relative_path=stored.relative_path,
                expected_sha256=stored.sha256,
                approved=False,
                reason="This deletion was not approved.",
            )
        with store.open_asset(stored.relative_path) as source:
            assert source.read() == content
    finally:
        engine.dispose()


def test_approved_cleanup_removes_only_orphan_and_records_audit(tmp_path) -> None:
    engine, store, _backend, cleanup = make_cleanup_service(tmp_path)
    content = b"orphaned-source-image"
    stored = store.store_bytes("orphan/approved.jpg", content)
    try:
        result = cleanup.cleanup_orphan(
            relative_path=stored.relative_path,
            expected_sha256=stored.sha256,
            approved=True,
            reason="Duplicate upload was verified by an operator.",
        )

        assert result == stored
        with pytest.raises(AssetStorageError):
            store.open_asset(stored.relative_path)
        with Session(engine) as session:
            events = session.scalars(
                select(AuditEvent).order_by(AuditEvent.created_at, AuditEvent.action)
            ).all()
            assert [event.action for event in events] == [
                "asset.orphan_cleanup_approved",
                "asset.orphan_cleanup_completed",
            ]
            assert events[0].details_json["sha256"] == hashlib.sha256(content).hexdigest()
            assert "verified by an operator" in events[0].details_json["reason"]
    finally:
        engine.dispose()


def test_cleanup_refuses_a_path_registered_in_database(tmp_path) -> None:
    engine, store, backend, cleanup = make_cleanup_service(tmp_path)
    stored = store.store_bytes("registered/frame.jpg", b"registered-image")
    backend.register_asset(
        sha256=stored.sha256,
        relative_path=stored.relative_path,
        media_type="image/jpeg",
        size_bytes=stored.size_bytes,
    )
    try:
        with pytest.raises(AssetNotOrphanError):
            cleanup.cleanup_orphan(
                relative_path=stored.relative_path,
                expected_sha256=stored.sha256,
                approved=True,
                reason="Operator confirmed this path is orphaned.",
            )
        with store.open_asset(stored.relative_path) as source:
            assert source.read() == b"registered-image"
    finally:
        engine.dispose()


def test_cleanup_refuses_a_changed_or_unapproved_hash(tmp_path) -> None:
    engine, store, _backend, cleanup = make_cleanup_service(tmp_path)
    stored = store.store_bytes("orphan/changed.jpg", b"current-bytes")
    try:
        with pytest.raises(AssetHashMismatchError):
            cleanup.cleanup_orphan(
                relative_path=stored.relative_path,
                expected_sha256="0" * 64,
                approved=True,
                reason="Operator confirmed this path is orphaned.",
            )
        with store.open_asset(stored.relative_path) as source:
            assert source.read() == b"current-bytes"
    finally:
        engine.dispose()


def test_cleanup_records_failure_if_hash_changes_before_unlink(tmp_path, monkeypatch) -> None:
    engine, store, _backend, cleanup = make_cleanup_service(tmp_path)
    stored = store.store_bytes("orphan/raced.jpg", b"raced-bytes")
    monkeypatch.setattr(store, "remove_if_matches", lambda *_: False)
    try:
        with pytest.raises(AssetHashMismatchError):
            cleanup.cleanup_orphan(
                relative_path=stored.relative_path,
                expected_sha256=stored.sha256,
                approved=True,
                reason="Operator confirmed this path is orphaned.",
            )
        with Session(engine) as session:
            actions = set(session.scalars(select(AuditEvent.action)).all())
            assert actions == {
                "asset.orphan_cleanup_approved",
                "asset.orphan_cleanup_failed",
            }
        with store.open_asset(stored.relative_path) as source:
            assert source.read() == b"raced-bytes"
    finally:
        engine.dispose()
