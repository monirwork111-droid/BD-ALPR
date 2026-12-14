import hashlib
import io
from pathlib import Path

from PIL import Image
import pytest
from sqlalchemy import create_engine

from bdalpr.backend.database import create_session_factory
from bdalpr.backend.models import Base
from bdalpr.backend.services import BackendService
from bdalpr.storage.asset_store import AssetStore
from bdalpr.storage.ingestion import AssetIngestionService
from bdalpr.storage.reconciliation import AssetReconciliationService


def make_test_jpeg() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (20, 12), color=(24, 48, 72)).save(buffer, format="JPEG")
    return buffer.getvalue()


def test_reconciliation_reports_matches_orphans_missing_and_hash_mismatches(
    tmp_path: Path,
) -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    backend = BackendService(create_session_factory(engine))
    store_root = tmp_path / "assets"
    store = AssetStore(store_root)
    ingestion = AssetIngestionService(store, backend)
    try:
        jpeg = make_test_jpeg()
        ingestion.ingest_stream(
            "registered/matched.jpg",
            io.BytesIO(jpeg),
        )
        orphan_content = b"file-without-database-row"
        store.store_bytes("orphan/only.bin", orphan_content)

        missing_content = b"database-row-without-file"
        backend.register_asset(
            sha256=hashlib.sha256(missing_content).hexdigest(),
            relative_path="missing/source.bin",
            media_type="application/octet-stream",
            size_bytes=len(missing_content),
        )

        stored_content = b"stored-bytes"
        store.store_bytes("mismatch/source.bin", stored_content)
        expected_content = b"different-database-bytes"
        backend.register_asset(
            sha256=hashlib.sha256(expected_content).hexdigest(),
            relative_path="mismatch/source.bin",
            media_type="application/octet-stream",
            size_bytes=len(expected_content),
        )

        temporary = store_root / "temporary" / ".bdalpr-crash.part"
        temporary.parent.mkdir(parents=True)
        temporary.write_bytes(b"partial-write")

        report = AssetReconciliationService(store, backend).reconcile()

        assert report.matched_paths == ("registered/matched.jpg",)
        assert [item.relative_path for item in report.orphan_files] == [
            "orphan/only.bin"
        ]
        assert [item.relative_path for item in report.missing_assets] == [
            "missing/source.bin"
        ]
        assert [item.relative_path for item in report.hash_mismatches] == [
            "mismatch/source.bin"
        ]
        assert report.temporary_paths == ("temporary/.bdalpr-crash.part",)
        assert report.unsafe_paths == ()
        assert report.scan_errors == ()
        assert report.has_issues is True

        # Reconciliation is report-only; it must not delete or rewrite data.
        assert (store_root / "orphan" / "only.bin").read_bytes() == orphan_content
        assert temporary.read_bytes() == b"partial-write"
    finally:
        engine.dispose()


def test_reconciliation_reports_clean_state_without_mutating_files(tmp_path: Path) -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    backend = BackendService(create_session_factory(engine))
    store = AssetStore(tmp_path / "assets")
    ingestion = AssetIngestionService(store, backend)
    try:
        ingestion.ingest_stream(
            "camera-01/frame.jpg",
            io.BytesIO(make_test_jpeg()),
        )
        report = AssetReconciliationService(store, backend).reconcile()

        assert report.matched_paths == ("camera-01/frame.jpg",)
        assert report.has_issues is False
        assert report.orphan_files == ()
        assert report.missing_assets == ()
        assert report.hash_mismatches == ()
    finally:
        engine.dispose()


def test_reconciliation_does_not_create_a_missing_storage_root(tmp_path: Path) -> None:
    root = tmp_path / "not-created"
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    backend = BackendService(create_session_factory(engine))
    try:
        report = AssetReconciliationService(AssetStore(root), backend).reconcile()
        assert report.has_issues is False
        assert not root.exists()
    finally:
        engine.dispose()


def test_storage_scan_reports_symlink_without_following_it(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / "secret.bin").write_bytes(b"outside")
    try:
        (root / "escape").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Directory symlinks are unavailable on this runner.")

    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    backend = BackendService(create_session_factory(engine))
    try:
        report = AssetReconciliationService(AssetStore(root), backend).reconcile()
        assert report.unsafe_paths == ("escape",)
        assert report.orphan_files == ()
        assert (outside / "secret.bin").read_bytes() == b"outside"
    finally:
        engine.dispose()
