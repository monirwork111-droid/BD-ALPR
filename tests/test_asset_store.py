import hashlib
import io
from pathlib import Path

import pytest

from bdalpr.backend.repositories import AssetValidationError
from bdalpr.storage.asset_store import (
    AssetSizeLimitError,
    AssetStorageConflictError,
    AssetStorageError,
    AssetStore,
)


def test_store_initializes_root_only_when_writing(tmp_path: Path) -> None:
    root = tmp_path / "app-data" / "assets"
    store = AssetStore(root)
    assert not root.exists()

    result = store.store_bytes("images/frame-001.jpg", b"plate-image")

    assert root.is_dir()
    assert result.relative_path == "images/frame-001.jpg"
    assert result.sha256 == hashlib.sha256(b"plate-image").hexdigest()
    assert result.size_bytes == len(b"plate-image")


def test_stream_write_and_read_round_trip(tmp_path: Path) -> None:
    store = AssetStore(tmp_path / "assets")
    source = io.BytesIO(b"streamed-video-frame")
    result = store.store_stream("camera-01/frames/frame.bin", source)

    with store.open_asset(result.relative_path) as stored:
        assert stored.read() == b"streamed-video-frame"


def test_existing_asset_path_is_never_overwritten(tmp_path: Path) -> None:
    store = AssetStore(tmp_path / "assets")
    store.store_bytes("source/image.jpg", b"original")

    with pytest.raises(AssetStorageConflictError):
        store.store_bytes("source/image.jpg", b"replacement")

    with store.open_asset("source/image.jpg") as stored:
        assert stored.read() == b"original"


def test_size_limit_failure_removes_temporary_file(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    store = AssetStore(root)

    with pytest.raises(AssetSizeLimitError):
        store.store_stream("source/large.bin", (b"1234", b"5678"), max_bytes=6)

    assert not (root / "source" / "large.bin").exists()
    assert list(root.rglob("*.part")) == []


def test_empty_and_non_bytes_streams_are_rejected(tmp_path: Path) -> None:
    store = AssetStore(tmp_path / "assets")
    with pytest.raises(AssetStorageError, match="Empty"):
        store.store_bytes("source/empty.bin", b"")
    with pytest.raises(AssetStorageError, match="bytes-like"):
        store.store_stream("source/not-bytes.bin", ("not-bytes",))


def test_asset_store_rejects_unsafe_relative_paths(tmp_path: Path) -> None:
    store = AssetStore(tmp_path / "assets")
    with pytest.raises(AssetValidationError):
        store.store_bytes("../outside.bin", b"no")


def test_open_missing_asset_does_not_create_storage_root(tmp_path: Path) -> None:
    root = tmp_path / "not-created"
    store = AssetStore(root)

    with pytest.raises(AssetStorageError):
        store.open_asset("missing.bin")

    assert not root.exists()


def test_symlink_parent_cannot_escape_storage_root(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    try:
        (root / "escape").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Directory symlinks are unavailable on this runner.")

    store = AssetStore(root)
    with pytest.raises(AssetStorageError):
        store.store_bytes("escape/payload.bin", b"blocked")
    assert not (outside / "payload.bin").exists()


def test_symlink_storage_root_is_rejected(tmp_path: Path) -> None:
    actual = tmp_path / "actual"
    actual.mkdir()
    link = tmp_path / "asset-root-link"
    try:
        link.symlink_to(actual, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Directory symlinks are unavailable on this runner.")

    with pytest.raises(AssetStorageError):
        AssetStore(link).store_bytes("asset.bin", b"blocked")



def test_remove_if_matches_only_deletes_expected_content(tmp_path: Path) -> None:
    store = AssetStore(tmp_path / "assets")
    stored = store.store_bytes("source/rollback.bin", b"temporary-content")

    assert store.remove_if_matches(stored.relative_path, "0" * 64) is False
    with store.open_asset(stored.relative_path) as existing:
        assert existing.read() == b"temporary-content"

    assert store.remove_if_matches(stored.relative_path, stored.sha256) is True
    with pytest.raises(AssetStorageError):
        store.open_asset(stored.relative_path)
