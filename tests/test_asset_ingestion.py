import hashlib
import io

import pytest
from PIL import Image
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from bdalpr.backend.database import create_session_factory
from bdalpr.backend.models import AuditEvent, Base, MediaAsset
from bdalpr.backend.repositories import AssetConflictError
from bdalpr.backend.services import BackendService
from bdalpr.storage.asset_store import AssetSizeLimitError, AssetStorageError, AssetStore
from bdalpr.storage.ingestion import (
    AssetIngestionError,
    AssetIngestionService,
    UnsupportedMediaTypeError,
    detect_media_type,
)



def make_image_bytes(image_format: str, size: tuple[int, int] = (128, 72)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color=(24, 48, 72)).save(buffer, format=image_format)
    return buffer.getvalue()


def make_service(tmp_path):
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    backend = BackendService(create_session_factory(engine))
    ingestion = AssetIngestionService(AssetStore(tmp_path / "assets"), backend)
    return engine, ingestion


def test_detect_media_type_from_supported_signatures() -> None:
    assert detect_media_type(b"\xff\xd8\xff" + b"rest") == "image/jpeg"
    assert detect_media_type(b"\x89PNG\r\n\x1a\nrest") == "image/png"
    assert detect_media_type(b"GIF89a" + b"rest") == "image/gif"
    assert detect_media_type(b"RIFF0000WEBP") == "image/webp"
    assert detect_media_type(b"RIFF0000AVI ") == "video/x-msvideo"
    assert detect_media_type(b"0000ftypisom") == "video/mp4"


def test_unknown_media_signature_is_rejected_before_storage(tmp_path) -> None:
    engine, ingestion = make_service(tmp_path)
    try:
        with pytest.raises(UnsupportedMediaTypeError):
            ingestion.ingest_stream("incoming/file.bin", io.BytesIO(b"not-media"))
        assert not (tmp_path / "assets").exists()
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 0
    finally:
        engine.dispose()


def test_ingestion_stores_hash_and_registers_detected_media_type(tmp_path) -> None:
    engine, ingestion = make_service(tmp_path)
    content = make_image_bytes("JPEG", (128, 72))
    source = io.BytesIO(content)
    try:
        result = ingestion.ingest_stream(
            "camera-01/2026/frame-001.jpg",
            source,
            metadata={"camera_id": "camera-01"},
        )
        assert result.stored.sha256 == hashlib.sha256(content).hexdigest()
        assert result.stored.size_bytes == len(content)
        assert result.asset.sha256 == result.stored.sha256
        assert result.asset.media_type == "image/jpeg"
        assert result.asset.width == 128
        assert result.asset.height == 72
        assert result.asset.relative_path == result.stored.relative_path
        assert source.tell() == len(content)

        with AssetStore(tmp_path / "assets").open_asset(result.stored.relative_path) as stored:
            assert stored.read() == content
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 1
    finally:
        engine.dispose()


def test_database_conflict_rolls_back_stored_file(tmp_path) -> None:
    engine, ingestion = make_service(tmp_path)
    content = make_image_bytes("PNG", (16, 12))
    try:
        first = ingestion.ingest_stream("incoming/first.png", io.BytesIO(content))
        with pytest.raises(AssetConflictError, match="another path"):
            ingestion.ingest_stream("incoming/second.png", io.BytesIO(content))

        store = AssetStore(tmp_path / "assets")
        with pytest.raises(AssetStorageError):
            store.open_asset("incoming/second.png")
        with store.open_asset(first.stored.relative_path) as stored:
            assert stored.read() == content
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 1
    finally:
        engine.dispose()


def test_failed_file_cleanup_reports_orphan_for_reconciliation(tmp_path, monkeypatch) -> None:
    engine, ingestion = make_service(tmp_path)
    content = make_image_bytes("JPEG", (24, 18))
    store = ingestion._store
    try:
        ingestion.ingest_stream("incoming/first.jpg", io.BytesIO(content))
        monkeypatch.setattr(store, "remove_if_matches", lambda *_: False)

        with pytest.raises(AssetIngestionError) as captured:
            ingestion.ingest_stream("incoming/second.jpg", io.BytesIO(content))

        orphan = captured.value.stored_asset
        assert orphan.relative_path == "incoming/second.jpg"
        assert orphan.sha256 == hashlib.sha256(content).hexdigest()
        with store.open_asset(orphan.relative_path) as stored:
            assert stored.read() == content
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 1
            assert session.scalar(select(func.count()).select_from(AuditEvent)) == 1
    finally:
        engine.dispose()


def test_ingestion_enforces_size_limit_and_does_not_register_metadata(tmp_path) -> None:
    engine, ingestion = make_service(tmp_path)
    content = make_image_bytes("JPEG", (16, 12))
    try:
        with pytest.raises(AssetSizeLimitError, match="size limit"):
            ingestion.ingest_stream(
                "incoming/large.jpg",
                io.BytesIO(content),
                max_bytes=4,
            )
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 0
    finally:
        engine.dispose()



def test_image_signature_without_valid_image_data_is_rejected(tmp_path) -> None:
    engine, ingestion = make_service(tmp_path)
    try:
        with pytest.raises(UnsupportedMediaTypeError, match="decoder"):
            ingestion.ingest_stream(
                "incoming/broken.jpg",
                io.BytesIO(b"\xff\xd8\xff" + b"not-a-real-jpeg"),
            )
        assert not (tmp_path / "assets").exists()
        with Session(engine) as session:
            assert session.scalar(select(func.count()).select_from(MediaAsset)) == 0
    finally:
        engine.dispose()
