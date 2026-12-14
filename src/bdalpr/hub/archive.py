"""Bounded, hash-verified extraction for untrusted model/dataset ZIP packages."""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile

from bdalpr.hub.manifest import ArchiveEntry, validate_archive_entries


class PackageArchiveError(ValueError):
    """Raised when a package archive violates safety or integrity constraints."""


@dataclass(frozen=True, slots=True)
class ArchiveInspection:
    extracted_files: tuple[str, ...]
    sha256_by_path: Mapping[str, str]
    total_uncompressed_bytes: int


def safe_extract_archive(
    archive_path: str | Path,
    destination: str | Path,
    *,
    expected_sha256: Mapping[str, str] | None = None,
    max_files: int = 100_000,
    max_total_bytes: int = 4 * 1024**3,
    max_file_bytes: int = 2 * 1024**3,
    max_compression_ratio: int = 200,
) -> ArchiveInspection:
    """Extract a ZIP into a new directory after path, size and SHA-256 checks.

    Existing destinations are never overwritten. Extraction occurs in a temporary
    sibling directory and is published with an atomic rename only after all checks pass.
    """
    source = Path(archive_path)
    target = Path(destination)
    if source.is_symlink() or not source.is_file():
        raise PackageArchiveError("Package archive must be a regular, non-symlink file.")
    if target.exists():
        raise PackageArchiveError("Destination already exists; refusing to overwrite it.")
    if min(max_files, max_total_bytes, max_file_bytes, max_compression_ratio) <= 0:
        raise ValueError("Archive safety limits must be positive.")

    expected = dict(expected_sha256) if expected_sha256 is not None else None
    if expected is not None:
        for member, digest in expected.items():
            if not _valid_sha256(digest):
                raise PackageArchiveError(f"Invalid expected SHA-256 for {member!r}.")
        issues = validate_archive_entries(tuple(ArchiveEntry(path) for path in expected))
        if issues:
            raise PackageArchiveError("Expected hash manifest contains unsafe paths.")

    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=f".{target.name}.extract-", dir=target.parent))
    try:
        try:
            archive = ZipFile(source)
        except BadZipFile as exc:
            raise PackageArchiveError("File is not a valid ZIP archive.") from exc

        with archive:
            infos = archive.infolist()
            entries = tuple(
                ArchiveEntry(
                    info.filename,
                    is_symlink=stat.S_ISLNK(info.external_attr >> 16),
                )
                for info in infos
            )
            issues = validate_archive_entries(entries)
            if issues:
                issue = issues[0]
                raise PackageArchiveError(f"{issue.code}: {issue.field}: {issue.message}")

            files = [info for info in infos if not info.is_dir()]
            if not files:
                raise PackageArchiveError("Package archive contains no files.")
            if len(files) > max_files:
                raise PackageArchiveError("Package contains too many files.")
            total_size = sum(info.file_size for info in files)
            if total_size > max_total_bytes:
                raise PackageArchiveError("Package exceeds the total uncompressed size limit.")

            hashes: dict[str, str] = {}
            written_total = 0
            for info in files:
                member = info.filename
                if info.flag_bits & 0x1:
                    raise PackageArchiveError(f"Encrypted archive member is not supported: {member}")
                if info.file_size > max_file_bytes:
                    raise PackageArchiveError(f"Archive member exceeds the file size limit: {member}")
                if info.file_size and (
                    info.compress_size == 0
                    or info.file_size > info.compress_size * max_compression_ratio
                ):
                    raise PackageArchiveError(f"Archive member compression ratio is too high: {member}")
                if expected is not None and member not in expected:
                    raise PackageArchiveError(f"Unexpected file not listed in manifest: {member}")

                relative = PurePosixPath(member)
                output = temporary.joinpath(*relative.parts)
                output.parent.mkdir(parents=True, exist_ok=True)
                digest = hashlib.sha256()
                written_file = 0
                with archive.open(info, "r") as input_stream, output.open("xb") as output_stream:
                    while chunk := input_stream.read(1024 * 1024):
                        written_file += len(chunk)
                        written_total += len(chunk)
                        if written_file > max_file_bytes or written_total > max_total_bytes:
                            raise PackageArchiveError("Archive expanded beyond configured size limits.")
                        digest.update(chunk)
                        output_stream.write(chunk)

                actual = digest.hexdigest()
                if expected is not None and actual != expected[member]:
                    raise PackageArchiveError(f"SHA-256 mismatch for archive member: {member}")
                hashes[member] = actual

            if expected is not None and set(expected) != set(hashes):
                missing = sorted(set(expected) - set(hashes))
                raise PackageArchiveError(f"Manifest files are missing from archive: {missing}")

        if target.exists():
            raise PackageArchiveError("Destination appeared during extraction; refusing to overwrite it.")
        os.replace(temporary, target)
        return ArchiveInspection(
            extracted_files=tuple(sorted(hashes)),
            sha256_by_path=hashes,
            total_uncompressed_bytes=written_total,
        )
    except Exception:  # noqa: BLE001 - remove temporary files before propagating any failure
        shutil.rmtree(temporary, ignore_errors=True)
        raise


def _valid_sha256(value: str) -> bool:
    return len(value) == 64 and all(character in "0123456789abcdef" for character in value)
