"""Idempotent persistence for derived video-frame assets."""

from __future__ import annotations

import hashlib
import io
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from bdalpr.backend.models import MediaAsset
from bdalpr.backend.services import BackendService
from bdalpr.storage.asset_store import (
    AssetSizeLimitError,
    AssetStorageConflictError,
    AssetStore,
    StoredAsset,
)
from bdalpr.storage.ingestion import (
    AssetIngestionError,
    MAX_IMAGE_PIXELS,
    inspect_media,
)
from bdalpr.storage.video_sampling import SampledVideoFrame

DEFAULT_MAX_DERIVED_BYTES = 256 * 1024 * 1024


@dataclass(frozen=True)
class PersistedVideoFrame:
    """Database and filesystem references for one immutable sampled frame."""

    frame_index: int
    timestamp_ms: int | None
    asset: MediaAsset
    stored: StoredAsset


class VideoFramePersistenceService:
    """Persist sampled PNG frames as ordinary, provenance-linked media assets.

    Paths are deterministic for a source asset and frame content. Repeating the
    same operation verifies and reuses existing files instead of overwriting
    them. Each frame is committed independently; callers can safely retry after
    a partial failure because completed frames are idempotent.
    """

    def __init__(self, store: AssetStore, backend: BackendService) -> None:
        self._store = store
        self._backend = backend

    def persist(
        self,
        source_asset_id: UUID,
        frames: Sequence[SampledVideoFrame],
        *,
        max_total_bytes: int = DEFAULT_MAX_DERIVED_BYTES,
        sampling_metadata: Mapping[str, int | str] | None = None,
    ) -> tuple[PersistedVideoFrame, ...]:
        if not isinstance(source_asset_id, UUID):
            raise ValueError("source_asset_id must be a UUID.")
        if not isinstance(frames, Sequence) or isinstance(frames, (str, bytes)):
            raise ValueError("frames must be a sequence of sampled video frames.")
        if not frames:
            raise ValueError("At least one sampled frame is required.")
        if type(max_total_bytes) is not int or max_total_bytes <= 0:
            raise ValueError("max_total_bytes must be a positive integer.")
        if sampling_metadata is not None:
            if not isinstance(sampling_metadata, Mapping):
                raise ValueError("sampling_metadata must be a mapping.")
            for key, value in sampling_metadata.items():
                if not isinstance(key, str) or not key.strip() or len(key) > 64:
                    raise ValueError("Sampling metadata keys must contain 1–64 characters.")
                if type(value) is int:
                    if value <= 0:
                        raise ValueError("Integer sampling metadata values must be positive.")
                elif not isinstance(value, str) or not value or len(value) > 128:
                    raise ValueError("Sampling metadata values must be positive integers or short strings.")

        previous_index = -1
        total_bytes = 0
        results: list[PersistedVideoFrame] = []
        for frame in frames:
            if not isinstance(frame, SampledVideoFrame):
                raise ValueError("Every item must be a SampledVideoFrame.")
            if type(frame.frame_index) is not int or frame.frame_index <= previous_index:
                raise ValueError("Frame indices must be strictly increasing and unique.")
            previous_index = frame.frame_index
            if frame.media_type != "image/png":
                raise ValueError("Only PNG sampled frames can be persisted.")
            if (
                type(frame.width) is not int
                or type(frame.height) is not int
                or frame.width <= 0
                or frame.height <= 0
                or frame.width * frame.height > MAX_IMAGE_PIXELS
            ):
                raise ValueError("Sampled frame dimensions are invalid or exceed the pixel limit.")
            if frame.timestamp_ms is not None and (
                type(frame.timestamp_ms) is not int or frame.timestamp_ms < 0
            ):
                raise ValueError("Frame timestamp must be a non-negative integer or None.")
            if not isinstance(frame.content, bytes) or not frame.content:
                raise ValueError("Sampled frame content must be non-empty bytes.")
            digest = hashlib.sha256(frame.content).hexdigest()
            if digest != frame.sha256:
                raise ValueError("Sampled frame SHA-256 does not match its content.")

            total_bytes += len(frame.content)
            if total_bytes > max_total_bytes:
                raise AssetSizeLimitError("Derived video frames exceed the configured size limit.")

            inspection = inspect_media(io.BytesIO(frame.content))
            if (
                inspection.media_type != "image/png"
                or inspection.width != frame.width
                or inspection.height != frame.height
            ):
                raise ValueError("Encoded PNG dimensions do not match sampled frame metadata.")

            relative_path = (
                f"derived/video-frames/{source_asset_id}/"
                f"frame-{frame.sha256}.png"
            )
            created = False
            try:
                try:
                    stored = self._store.store_bytes(
                        relative_path,
                        frame.content,
                        max_bytes=max_total_bytes,
                    )
                    created = True
                except AssetStorageConflictError:
                    stored = self._store.inspect_asset(relative_path)
                if stored.sha256 != frame.sha256 or stored.size_bytes != len(frame.content):
                    raise AssetStorageConflictError(
                        "A derived-frame path already contains different content."
                    )
                asset = self._backend.register_asset(
                    sha256=stored.sha256,
                    relative_path=stored.relative_path,
                    media_type="image/png",
                    size_bytes=stored.size_bytes,
                    width=frame.width,
                    height=frame.height,
                    metadata={
                        "asset_kind": "derived_video_frame",
                        "source_asset_id": str(source_asset_id),
                        "frame_index": frame.frame_index,
                        "timestamp_ms": frame.timestamp_ms,
                        "sha256": frame.sha256,
                        "sampling": dict(sampling_metadata or {}),
                    },
                )
            except Exception as original_error:
                if not created:
                    existing_reference = StoredAsset(
                        relative_path=relative_path,
                        sha256=frame.sha256,
                        size_bytes=len(frame.content),
                    )
                    raise AssetIngestionError(
                        "An existing derived frame could not be registered; "
                        "manual reconciliation is required.",
                        stored_asset=existing_reference,
                    ) from original_error
                if created:
                    try:
                        removed = self._store.remove_if_matches(relative_path, frame.sha256)
                        if not removed:
                            raise AssetIngestionError(
                                "Derived frame registration failed and the stored file "
                                "could not be safely removed; manual reconciliation is required.",
                                stored_asset=StoredAsset(
                                    relative_path=relative_path,
                                    sha256=frame.sha256,
                                    size_bytes=len(frame.content),
                                ),
                            ) from original_error
                    except AssetIngestionError:
                        raise
                    except Exception as cleanup_error:
                        raise AssetIngestionError(
                            "Derived frame registration failed and file cleanup failed; "
                            "manual orphan reconciliation is required.",
                            stored_asset=StoredAsset(
                                relative_path=relative_path,
                                sha256=frame.sha256,
                                size_bytes=len(frame.content),
                            ),
                        ) from cleanup_error
                raise original_error

            results.append(
                PersistedVideoFrame(
                    frame_index=frame.frame_index,
                    timestamp_ms=frame.timestamp_ms,
                    asset=asset,
                    stored=stored,
                )
            )

        return tuple(results)
