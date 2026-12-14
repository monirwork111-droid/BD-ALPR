"""Tests for bounded, hash-verified package archive extraction."""

from __future__ import annotations

import hashlib
import stat
from collections.abc import Mapping
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pytest

from bdalpr.hub import PackageArchiveError, safe_extract_archive


def _write_zip(path: Path, entries: Mapping[str, bytes]) -> None:
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        for name, content in entries.items():
            archive.writestr(name, content)


def test_safe_extract_verifies_hashes_and_publishes_atomically(tmp_path) -> None:
    payload = b"validated model weights"
    archive_path = tmp_path / "package.zip"
    _write_zip(archive_path, {"weights/model.onnx": payload})
    destination = tmp_path / "installed-package"

    result = safe_extract_archive(
        archive_path,
        destination,
        expected_sha256={"weights/model.onnx": hashlib.sha256(payload).hexdigest()},
    )

    assert (destination / "weights/model.onnx").read_bytes() == payload
    assert result.extracted_files == ("weights/model.onnx",)
    assert result.total_uncompressed_bytes == len(payload)


def test_safe_extract_rejects_hash_mismatch_without_publishing(tmp_path) -> None:
    archive_path = tmp_path / "package.zip"
    _write_zip(archive_path, {"weights/model.onnx": b"actual"})
    destination = tmp_path / "installed-package"

    with pytest.raises(PackageArchiveError, match="SHA-256 mismatch"):
        safe_extract_archive(
            archive_path,
            destination,
            expected_sha256={"weights/model.onnx": "0" * 64},
        )

    assert not destination.exists()


def test_safe_extract_rejects_path_traversal(tmp_path) -> None:
    archive_path = tmp_path / "package.zip"
    _write_zip(archive_path, {"../escape.txt": b"outside"})
    destination = tmp_path / "installed-package"

    with pytest.raises(PackageArchiveError, match="unsafe_path"):
        safe_extract_archive(archive_path, destination)

    assert not destination.exists()
    assert not (tmp_path / "escape.txt").exists()


def test_safe_extract_rejects_symlinks(tmp_path) -> None:
    archive_path = tmp_path / "package.zip"
    link = ZipInfo("links/escape")
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    with ZipFile(archive_path, "w") as archive:
        archive.writestr(link, "target.txt")
    destination = tmp_path / "installed-package"

    with pytest.raises(PackageArchiveError, match="symlink_forbidden"):
        safe_extract_archive(archive_path, destination)

    assert not destination.exists()


def test_safe_extract_enforces_total_and_per_file_limits(tmp_path) -> None:
    archive_path = tmp_path / "package.zip"
    _write_zip(archive_path, {"large.bin": b"x" * 128})
    with pytest.raises(PackageArchiveError, match="total uncompressed size"):
        safe_extract_archive(archive_path, tmp_path / "total", max_total_bytes=64)
    with pytest.raises(PackageArchiveError, match="file size limit"):
        safe_extract_archive(archive_path, tmp_path / "single", max_file_bytes=64)


def test_safe_extract_rejects_zip_bomb_compression_ratio(tmp_path) -> None:
    archive_path = tmp_path / "package.zip"
    _write_zip(archive_path, {"zeros.bin": b"0" * 100_000})
    with pytest.raises(PackageArchiveError, match="compression ratio"):
        safe_extract_archive(archive_path, tmp_path / "installed", max_compression_ratio=5)


def test_safe_extract_refuses_existing_destination_and_unlisted_files(tmp_path) -> None:
    archive_path = tmp_path / "package.zip"
    _write_zip(archive_path, {"weights/model.onnx": b"data"})
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(PackageArchiveError, match="already exists"):
        safe_extract_archive(archive_path, existing)

    with pytest.raises(PackageArchiveError, match="Unexpected file"):
        safe_extract_archive(
            archive_path,
            tmp_path / "unlisted",
            expected_sha256={},
        )


def test_safe_extract_rejects_invalid_zip_and_missing_manifest_file(tmp_path) -> None:
    invalid = tmp_path / "invalid.zip"
    invalid.write_bytes(b"not a zip")
    with pytest.raises(PackageArchiveError, match="valid ZIP"):
        safe_extract_archive(invalid, tmp_path / "invalid-output")

    archive_path = tmp_path / "package.zip"
    _write_zip(archive_path, {"weights/model.onnx": b"data"})
    with pytest.raises(PackageArchiveError, match="missing from archive"):
        safe_extract_archive(
            archive_path,
            tmp_path / "missing",
            expected_sha256={
                "weights/model.onnx": hashlib.sha256(b"data").hexdigest(),
                "weights/extra.onnx": hashlib.sha256(b"extra").hexdigest(),
            },
        )



def test_safe_extract_rejects_empty_archives_and_reserved_windows_names(tmp_path) -> None:
    empty = tmp_path / "empty.zip"
    with ZipFile(empty, "w"):
        pass
    with pytest.raises(PackageArchiveError, match="contains no files"):
        safe_extract_archive(empty, tmp_path / "empty-output")

    reserved = tmp_path / "reserved.zip"
    _write_zip(reserved, {"models/CON.onnx": b"weights"})
    with pytest.raises(PackageArchiveError, match="unsafe_path"):
        safe_extract_archive(reserved, tmp_path / "reserved-output")
