"""Sagas that coordinate immutable media writes with database metadata."""

from __future__ import annotations

import warnings
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, BinaryIO

from bdalpr.backend.models import MediaAsset
from bdalpr.backend.services import BackendService, asset_registry_lock
from bdalpr.storage.asset_store import (
    DEFAULT_MAX_ASSET_BYTES,
    AssetSizeLimitError,
    AssetStore,
    StoredAsset,
)


class UnsupportedMediaTypeError(ValueError):
    """Raised when file signatures do not identify a supported media type."""


class MediaDecoderUnavailableError(RuntimeError):
    """Raised when a required image or video decoder is unavailable."""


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


@dataclass(frozen=True)
class MediaInspection:
    """Content-derived media metadata from image or first-video-frame inspection."""

    media_type: str
    width: int | None = None
    height: int | None = None
    duration_ms: int | None = None


MAX_IMAGE_PIXELS = 50_000_000
_IMAGE_FORMATS = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/gif": "GIF",
    "image/webp": "WEBP",
}
_VIDEO_FORMATS = {
    "video/x-msvideo": {"avi"},
    "video/mp4": {"mov", "mp4", "m4a", "3gp", "3g2", "mj2"},
}


def _inspect_video(source: BinaryIO, media_type: str) -> MediaInspection:
    """Open a video container and decode its first frame before accepting it."""
    try:
        import av
    except ImportError as exc:
        raise MediaDecoderUnavailableError(
            "Install the backend extra with PyAV to enable video decoder validation."
        ) from exc

    container = None
    try:
        container = av.open(source, mode="r")
        format_names = set((container.format.name or "").split(","))
        if not format_names.intersection(_VIDEO_FORMATS[media_type]):
            raise UnsupportedMediaTypeError(
                "Video decoder container format does not match the file signature."
            )

        streams = tuple(container.streams.video)
        if not streams:
            raise UnsupportedMediaTypeError("Video container has no video stream.")
        stream = streams[0]
        declared_width = int(stream.codec_context.width or 0)
        declared_height = int(stream.codec_context.height or 0)
        if (
            declared_width <= 0
            or declared_height <= 0
            or declared_width * declared_height > MAX_IMAGE_PIXELS
        ):
            raise UnsupportedMediaTypeError(
                "Video stream dimensions are invalid or exceed the pixel limit."
            )

        frame = next(container.decode(stream), None)
        if frame is None:
            raise UnsupportedMediaTypeError("Video stream contains no decodable frames.")

        width = int(frame.width)
        height = int(frame.height)
        if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
            raise UnsupportedMediaTypeError(
                "Video frame dimensions are invalid or exceed the pixel limit."
            )

        duration_ms = None
        if stream.duration is not None and stream.time_base is not None:
            duration_value = float(stream.duration * stream.time_base * 1000)
            if 0 < duration_value < 9_223_372_036_854_775_807:
                duration_ms = int(duration_value)
        if duration_ms is None and container.duration is not None:
            duration_value = float(container.duration * 1000 / av.time_base)
            if 0 < duration_value < 9_223_372_036_854_775_807:
                duration_ms = int(duration_value)

        return MediaInspection(
            media_type=media_type,
            width=width,
            height=height,
            duration_ms=duration_ms,
        )
    except UnsupportedMediaTypeError:
        raise
    except Exception as exc:
        raise UnsupportedMediaTypeError(
            "Video decoder rejected the uploaded file or its first frame."
        ) from exc
    finally:
        if container is not None:
            container.close()


def inspect_media(source: BinaryIO) -> MediaInspection:
    """Sniff media signatures, verify still images and decode the first video frame."""
    try:
        original_position = source.tell()
        prefix = source.read(32)
        source.seek(original_position)
    except (AttributeError, OSError) as exc:
        raise ValueError("Asset source must be a seekable binary stream.") from exc

    media_type = detect_media_type(prefix)
    expected_format = _IMAGE_FORMATS.get(media_type)
    if expected_format is None:
        if media_type in _VIDEO_FORMATS:
            from bdalpr.storage.video_sampling_isolated import inspect_video_isolated

            try:
                return inspect_video_isolated(source, media_type)
            finally:
                source.seek(original_position)
        return MediaInspection(media_type=media_type)

    try:
        from PIL import Image, UnidentifiedImageError
    except ImportError as exc:
        raise MediaDecoderUnavailableError(
            "Install the backend extra to enable image decoder validation."
        ) from exc

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            source.seek(original_position)
            with Image.open(source) as image:
                width, height = image.size
                if image.format != expected_format:
                    raise UnsupportedMediaTypeError(
                        "Image decoder format does not match the file signature."
                    )
                if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                    raise UnsupportedMediaTypeError(
                        "Image dimensions are invalid or exceed the pixel limit."
                    )
                image.verify()
    except UnsupportedMediaTypeError:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        SyntaxError,
        UnidentifiedImageError,
        ValueError,
    ) as exc:
        raise UnsupportedMediaTypeError(
            "Image decoder rejected the uploaded file."
        ) from exc
    finally:
        source.seek(original_position)

    return MediaInspection(
        media_type=media_type,
        width=width,
        height=height,
    )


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
        metadata: Mapping[str, Any] | None = None,
        max_bytes: int = DEFAULT_MAX_ASSET_BYTES,
    ) -> IngestedAsset:
        """Sniff, stream/hash/store the file, then register its metadata."""
        with asset_registry_lock():
            try:
                original_position = source.tell()
                source.seek(0, 2)
                source_size = source.tell()
                source.seek(original_position)
            except (AttributeError, OSError) as exc:
                raise ValueError("Asset source must be a seekable binary stream.") from exc
            if source_size > max_bytes:
                raise AssetSizeLimitError("Asset exceeds the configured size limit.")
            inspection = inspect_media(source)
            stored = self._store.store_stream(
                relative_path,
                source,
                max_bytes=max_bytes,
            )
            try:
                asset = self._backend.register_asset(
                    sha256=stored.sha256,
                    relative_path=stored.relative_path,
                    media_type=inspection.media_type,
                    size_bytes=stored.size_bytes,
                    width=inspection.width,
                    height=inspection.height,
                    duration_ms=inspection.duration_ms,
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
