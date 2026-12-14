"""Sagas that coordinate immutable media writes with database metadata."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, BinaryIO

from bdalpr.backend.models import MediaAsset
from bdalpr.backend.services import BackendService, asset_registry_lock
from bdalpr.storage.asset_store import (
    DEFAULT_MAX_ASSET_BYTES,
    AssetStore,
    StoredAsset,
)


class UnsupportedMediaTypeError(ValueError):
    """Raised when file signatures do not identify a supported media type."""


class AssetIngestionError(RuntimeError):
    """Database registration failed and the stored file could not be safely removed."""

    def __init__(self, message: str, *, stored_asset: StoredAsset) -> None:
        super().__init__(message)
        self.stored_asset = stored_asset


@dataclass(frozen=True)
class IngestedAsset:
    """Database metadata and its corresponding stored binary asset."""

    asset: MediaAsset
    stored: StoredAsset


def detect_media_type(prefix: bytes) -> str:
    """Identify supported image/video types from file signatures, not client MIME."""
    if prefix.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if prefix.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if prefix.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(prefix) >= 12 and prefix[:4] == b"RIFF" and prefix[8:12] == b"WEBP":
        return "image/webp"
    if len(prefix) >= 12 and prefix[:4] == b"RIFF" and prefix[8:12] == b"AVI ":
        return "video/x-msvideo"
    if len(prefix) >= 12 and prefix[4:8] == b"ftyp":
        return "video/mp4"
    raise UnsupportedMediaTypeError("Asset signature is not a supported image or video type.")


class AssetIngestionService:
    """Store verified media, commit metadata, and compensate on database failure.

    Filesystem and database transactions cannot be committed atomically together.
    The file is written first; a database failure triggers hash-guarded cleanup.
    If cleanup is unsafe or fails, AssetIngestionError exposes the orphan path/hash.
    """

    def __init__(self, store: AssetStore, backend: BackendService) -> None:
        self._store = store
        self._backend = backend

    def ingest_stream(
        self,
        relative_path: str,
        source: BinaryIO,
        *,
        width: int | None = None,
        height: int | None = None,
        duration_ms: int | None = None,
        metadata: Mapping[str, Any] | None = None,
        max_bytes: int = DEFAULT_MAX_ASSET_BYTES,
    ) -> IngestedAsset:
        """Sniff, stream/hash/store the file, then register its metadata."""
        with asset_registry_lock():
            try:
                original_position = source.tell()
                prefix = source.read(32)
                source.seek(original_position)
            except (AttributeError, OSError) as exc:
                raise ValueError("Asset source must be a seekable binary stream.") from exc

            media_type = detect_media_type(prefix)
            stored = self._store.store_stream(
                relative_path,
                source,
                max_bytes=max_bytes,
            )
            try:
                asset = self._backend.register_asset(
                    sha256=stored.sha256,
                    relative_path=stored.relative_path,
                    media_type=media_type,
                    size_bytes=stored.size_bytes,
                    width=width,
                    height=height,
                    duration_ms=duration_ms,
                    metadata=metadata,
                )
            except Exception as original_error:
                try:
                    removed = self._store.remove_if_matches(
                        stored.relative_path,
                        stored.sha256,
                    )
                except Exception as cleanup_error:
                    raise AssetIngestionError(
                        "Database registration failed and file cleanup failed; "
                        "manual orphan reconciliation is required.",
                        stored_asset=stored,
                    ) from cleanup_error
                if not removed:
                    raise AssetIngestionError(
                        "Database registration failed and the stored file hash changed; "
                        "manual orphan reconciliation is required.",
                        stored_asset=stored,
                    ) from original_error
                raise
            return IngestedAsset(asset=asset, stored=stored)
