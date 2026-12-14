"""Path-contained, streaming and atomic storage for immutable source assets."""

import hashlib
import os
import tempfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from bdalpr.backend.repositories import normalize_relative_asset_path

DEFAULT_MAX_ASSET_BYTES = 2 * 1024 * 1024 * 1024
_CHUNK_SIZE = 1024 * 1024


class AssetStorageError(OSError):
    """Raised when a safe asset read or write cannot be completed."""


class AssetStorageConflictError(AssetStorageError):
    """Raised when a target path already contains another stored file."""


class AssetSizeLimitError(AssetStorageError):
    """Raised when an incoming stream exceeds the configured size limit."""


@dataclass(frozen=True)
class StoredAsset:
    """Metadata returned after an atomic asset write."""

    relative_path: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class AssetStoreInventory:
    """Read-only inventory of regular files and unsafe/transient entries."""

    files: tuple[StoredAsset, ...] = ()
    temporary_paths: tuple[str, ...] = ()
    unsafe_paths: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()


class AssetStore:
    """Store files below one root without overwriting existing paths."""

    def __init__(self, root: Path) -> None:
        self._root = Path(root)

    def store_bytes(
        self,
        relative_path: str,
        content: bytes,
        *,
        max_bytes: int = DEFAULT_MAX_ASSET_BYTES,
    ) -> StoredAsset:
        """Convenience wrapper for a single bytes object."""
        return self.store_stream(relative_path, (content,), max_bytes=max_bytes)

    def store_stream(
        self,
        relative_path: str,
        source: BinaryIO | Iterable[bytes],
        *,
        max_bytes: int = DEFAULT_MAX_ASSET_BYTES,
    ) -> StoredAsset:
        """Stream to a same-directory temporary file, fsync, then publish without overwrite."""
        safe_path = normalize_relative_asset_path(relative_path)
        if type(max_bytes) is not int or max_bytes <= 0:
            raise ValueError("max_bytes must be a positive integer.")

        destination = self._prepare_destination(safe_path)
        if destination.exists() or destination.is_symlink():
            raise AssetStorageConflictError("Asset path already exists; overwrite is disabled.")

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".bdalpr-",
            suffix=".part",
            dir=destination.parent,
        )
        temporary_path = Path(temporary_name)
        digest = hashlib.sha256()
        total_bytes = 0

        try:
            with os.fdopen(descriptor, "wb") as output:
                for chunk in self._iter_chunks(source):
                    if not isinstance(chunk, (bytes, bytearray, memoryview)):
                        raise AssetStorageError("Asset stream must yield bytes-like chunks.")
                    chunk_bytes = bytes(chunk)
                    if not chunk_bytes:
                        continue
                    total_bytes += len(chunk_bytes)
                    if total_bytes > max_bytes:
                        raise AssetSizeLimitError("Asset exceeds the configured size limit.")
                    digest.update(chunk_bytes)
                    output.write(chunk_bytes)

                if total_bytes == 0:
                    raise AssetStorageError("Empty asset files are not accepted.")
                output.flush()
                os.fsync(output.fileno())

            if destination.exists() or destination.is_symlink():
                raise AssetStorageConflictError("Asset path was created by another operation.")
            try:
                os.link(temporary_path, destination, follow_symlinks=False)
            except FileExistsError as exc:
                raise AssetStorageConflictError(
                    "Asset path was created by another operation."
                ) from exc
            except OSError as exc:
                raise AssetStorageError(
                    "Atomic no-overwrite file publication is unavailable on this filesystem."
                ) from exc

            return StoredAsset(
                relative_path=safe_path,
                sha256=digest.hexdigest(),
                size_bytes=total_bytes,
            )
        finally:
            temporary_path.unlink(missing_ok=True)

    def open_asset(self, relative_path: str) -> BinaryIO:
        """Open an existing regular file after checking every path component."""
        safe_path = normalize_relative_asset_path(relative_path)
        destination = self._prepare_existing_file(safe_path)
        return destination.open("rb")

    def inspect_asset(self, relative_path: str) -> StoredAsset:
        """Hash one existing regular file without changing the filesystem."""
        safe_path = normalize_relative_asset_path(relative_path)
        destination = self._prepare_existing_file(safe_path)
        before = destination.stat()
        digest = hashlib.sha256()
        size_bytes = 0
        with destination.open("rb") as source:
            for chunk in iter(lambda: source.read(_CHUNK_SIZE), b""):
                digest.update(chunk)
                size_bytes += len(chunk)
        after = destination.stat()
        if (
            before.st_size != after.st_size
            or before.st_mtime_ns != after.st_mtime_ns
            or size_bytes != after.st_size
        ):
            raise AssetStorageError("Asset changed while it was being inspected.")
        return StoredAsset(
            relative_path=safe_path,
            sha256=digest.hexdigest(),
            size_bytes=size_bytes,
        )

    def scan(self) -> AssetStoreInventory:
        """Return a read-only, symlink-aware inventory of files below the storage root."""
        if self._root.is_symlink():
            return AssetStoreInventory(unsafe_paths=("<storage-root>",))
        if not self._root.exists():
            return AssetStoreInventory()
        try:
            root = self._root.resolve(strict=True)
        except OSError:
            return AssetStoreInventory(errors=("<storage-root>:unavailable",))
        if not root.is_dir():
            return AssetStoreInventory(errors=("<storage-root>:not-a-directory",))

        files: list[StoredAsset] = []
        temporary_paths: list[str] = []
        unsafe_paths: list[str] = []
        errors: list[str] = []

        def record_walk_error(error: OSError) -> None:
            errors.append(f"<walk>:{type(error).__name__}")

        for current, directory_names, file_names in os.walk(
            root,
            topdown=True,
            followlinks=False,
            onerror=record_walk_error,
        ):
            current_path = Path(current)
            safe_directories: list[str] = []
            for directory_name in sorted(directory_names):
                directory = current_path / directory_name
                relative = directory.relative_to(root).as_posix()
                if directory.is_symlink() or not directory.is_dir():
                    unsafe_paths.append(relative)
                else:
                    safe_directories.append(directory_name)
            directory_names[:] = safe_directories

            for file_name in sorted(file_names):
                candidate = current_path / file_name
                relative = candidate.relative_to(root).as_posix()
                if candidate.is_symlink():
                    unsafe_paths.append(relative)
                    continue
                if file_name.startswith(".bdalpr-") and file_name.endswith(".part"):
                    temporary_paths.append(relative)
                    continue
                try:
                    safe_relative = normalize_relative_asset_path(relative)
                    resolved = candidate.resolve(strict=True)
                    if not resolved.is_relative_to(root) or not resolved.is_file():
                        unsafe_paths.append(relative)
                        continue
                    before = resolved.stat()
                    digest = hashlib.sha256()
                    size_bytes = 0
                    with resolved.open("rb") as source:
                        for chunk in iter(lambda: source.read(_CHUNK_SIZE), b""):
                            digest.update(chunk)
                            size_bytes += len(chunk)
                    after = resolved.stat()
                    if (
                        before.st_size != after.st_size
                        or before.st_mtime_ns != after.st_mtime_ns
                        or size_bytes != after.st_size
                    ):
                        errors.append(f"{relative}:changed-during-scan")
                        continue
                    files.append(
                        StoredAsset(
                            relative_path=safe_relative,
                            sha256=digest.hexdigest(),
                            size_bytes=size_bytes,
                        )
                    )
                except (OSError, ValueError):
                    errors.append(f"{relative}:unreadable-or-invalid")

        return AssetStoreInventory(
            files=tuple(files),
            temporary_paths=tuple(temporary_paths),
            unsafe_paths=tuple(unsafe_paths),
            errors=tuple(errors),
        )

    def remove_if_matches(self, relative_path: str, expected_sha256: str) -> bool:
        """Remove a stored file only when its current content matches the expected hash."""
        safe_path = normalize_relative_asset_path(relative_path)
        if len(expected_sha256) != 64 or any(
            character not in "0123456789abcdef" for character in expected_sha256
        ):
            raise ValueError("expected_sha256 must be 64 lowercase hexadecimal characters.")

        destination = self._prepare_existing_file(safe_path)
        digest = hashlib.sha256()
        with destination.open("rb") as source:
            for chunk in iter(lambda: source.read(_CHUNK_SIZE), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected_sha256:
            return False
        destination.unlink()
        return True

    @staticmethod
    def _iter_chunks(source: BinaryIO | Iterable[bytes]) -> Iterator[bytes]:
        if hasattr(source, "read"):
            while True:
                chunk = source.read(_CHUNK_SIZE)
                if not chunk:
                    break
                yield chunk
            return
        yield from source

    def _prepare_root(self) -> Path:
        if self._root.is_symlink():
            raise AssetStorageError("Asset storage root cannot be a symbolic link.")
        try:
            self._root.mkdir(parents=True, exist_ok=True)
            if self._root.is_symlink():
                raise AssetStorageError("Asset storage root cannot be a symbolic link.")
            root = self._root.resolve(strict=True)
        except OSError as exc:
            raise AssetStorageError("Asset storage root is unavailable.") from exc
        if not root.is_dir():
            raise AssetStorageError("Asset storage root must be a directory.")
        return root

    def _prepare_destination(self, safe_path: str) -> Path:
        root = self._prepare_root()
        segments = safe_path.split("/")
        parent = root
        for segment in segments[:-1]:
            parent = parent / segment
            if parent.is_symlink():
                raise AssetStorageError("Symbolic-link directories are not allowed.")
            try:
                parent.mkdir(exist_ok=True)
            except OSError as exc:
                raise AssetStorageError("Asset parent directory cannot be created.") from exc
            if parent.is_symlink() or not parent.is_dir():
                raise AssetStorageError("Asset parent must be a regular directory.")
            resolved_parent = parent.resolve(strict=True)
            if not resolved_parent.is_relative_to(root):
                raise AssetStorageError("Asset path escapes the configured storage root.")
            parent = resolved_parent

        destination = parent / segments[-1]
        if destination.is_symlink():
            raise AssetStorageError("Symbolic-link asset targets are not allowed.")
        return destination

    def _prepare_existing_file(self, safe_path: str) -> Path:
        if self._root.is_symlink() or not self._root.is_dir():
            raise AssetStorageError("Asset storage root is unavailable or unsafe.")
        root = self._root.resolve(strict=True)
        segments = safe_path.split("/")
        parent = root
        for segment in segments[:-1]:
            parent = parent / segment
            if parent.is_symlink() or not parent.is_dir():
                raise AssetStorageError("Asset directory is unavailable or unsafe.")
            parent = parent.resolve(strict=True)
            if not parent.is_relative_to(root):
                raise AssetStorageError("Asset path escapes the configured storage root.")

        destination = parent / segments[-1]
        if destination.is_symlink() or not destination.is_file():
            raise AssetStorageError("Asset file is unavailable or unsafe.")
        resolved_destination = destination.resolve(strict=True)
        if not resolved_destination.is_relative_to(root):
            raise AssetStorageError("Asset path escapes the configured storage root.")
        return resolved_destination
