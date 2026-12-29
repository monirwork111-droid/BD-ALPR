"""Deterministic, bounded AVI/MP4 frame sampling without modifying source media."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from itertools import islice
from typing import BinaryIO

from bdalpr.storage.ingestion import (
    MAX_IMAGE_PIXELS,
    UnsupportedMediaTypeError,
    _VIDEO_FORMATS,
)

DEFAULT_FRAME_STRIDE = 30
DEFAULT_MAX_DECODED_FRAMES = 900
DEFAULT_MAX_SAMPLED_FRAMES = 30
DEFAULT_MAX_TOTAL_OUTPUT_BYTES = 256 * 1024 * 1024


class _BoundedBytesIO(io.BytesIO):
    """A PNG output buffer that refuses writes beyond its byte budget."""

    def __init__(self, max_bytes: int) -> None:
        super().__init__()
        self._max_bytes = max_bytes

    def write(self, data: bytes) -> int:
        current_size = self.getbuffer().nbytes
        if max(current_size, self.tell() + len(data)) > self._max_bytes:
            raise UnsupportedMediaTypeError(
                "Sampled video frames exceed the configured output-byte limit."
            )
        return super().write(data)


@dataclass(frozen=True)
class SampledVideoFrame:
    """A deterministic decoded frame and its integrity metadata."""

    frame_index: int
    timestamp_ms: int | None
    width: int
    height: int
    media_type: str
    sha256: str
    content: bytes


def sample_video_frames(
    source: BinaryIO,
    media_type: str,
    *,
    frame_stride: int = DEFAULT_FRAME_STRIDE,
    max_decoded_frames: int = DEFAULT_MAX_DECODED_FRAMES,
    max_sampled_frames: int | None = None,
    max_pixels: int = MAX_IMAGE_PIXELS,
    max_total_output_bytes: int = DEFAULT_MAX_TOTAL_OUTPUT_BYTES,
) -> tuple[SampledVideoFrame, ...]:
    """Decode at most max_decoded_frames and retain every frame_stride-th PNG.

    The source stream is never modified and its position is restored. This
    bounds decoded frame count and cumulative encoded PNG bytes. It does not
    bound decoder wall-clock time or the memory used internally by the codec.
    """
    if media_type not in _VIDEO_FORMATS:
        raise ValueError("media_type must be a supported AVI or MP4 type.")
    for name, value in (
        ("frame_stride", frame_stride),
        ("max_decoded_frames", max_decoded_frames),
        ("max_pixels", max_pixels),
        ("max_total_output_bytes", max_total_output_bytes),
    ):
        if type(value) is not int or value <= 0:
            raise ValueError(f"{name} must be a positive integer.")
    if max_sampled_frames is None:
        max_sampled_frames = min(DEFAULT_MAX_SAMPLED_FRAMES, max_decoded_frames)
    elif type(max_sampled_frames) is not int or max_sampled_frames <= 0:
        raise ValueError("max_sampled_frames must be a positive integer.")
    elif max_sampled_frames > max_decoded_frames:
        raise ValueError("max_sampled_frames cannot exceed max_decoded_frames.")

    try:
        original_position = source.tell()
        source.seek(original_position)
    except (AttributeError, OSError) as exc:
        raise ValueError("Video source must be a seekable binary stream.") from exc

    try:
        import av
    except ImportError as exc:
        from bdalpr.storage.ingestion import MediaDecoderUnavailableError

        raise MediaDecoderUnavailableError(
            "Install the backend extra with PyAV to enable video frame sampling."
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
        # Keep decoder parallelism predictable on desktop hosts. This is not a
        # hard cap on codec-internal memory, but avoids frame/thread fan-out.
        stream.codec_context.thread_count = 1
        declared_width = int(stream.codec_context.width or 0)
        declared_height = int(stream.codec_context.height or 0)
        if (
            declared_width <= 0
            or declared_height <= 0
            or declared_width * declared_height > max_pixels
        ):
            raise UnsupportedMediaTypeError(
                "Video stream dimensions are invalid or exceed the pixel limit."
            )

        sampled: list[SampledVideoFrame] = []
        total_output_bytes = 0
        for frame_index, frame in enumerate(
            islice(container.decode(stream), max_decoded_frames)
        ):
            width, height = int(frame.width), int(frame.height)
            if width <= 0 or height <= 0 or width * height > max_pixels:
                raise UnsupportedMediaTypeError(
                    "Decoded video frame dimensions are invalid or exceed the pixel limit."
                )
            if frame_index % frame_stride != 0:
                continue
            if len(sampled) >= max_sampled_frames:
                break
            image = frame.to_image()
            remaining_bytes = max_total_output_bytes - total_output_bytes
            if remaining_bytes <= 0:
                raise UnsupportedMediaTypeError(
                    "Sampled video frames exceed the configured output-byte limit."
                )
            output = _BoundedBytesIO(remaining_bytes)
            try:
                image.save(output, format="PNG", optimize=False)
            finally:
                # PyAV returns a Pillow image; release its pixel buffer before
                # decoding the next frame, including when PNG encoding fails.
                image.close()
            payload = output.getvalue()
            if not payload:
                raise UnsupportedMediaTypeError("Video frame encoder returned empty content.")
            total_output_bytes += len(payload)
            timestamp_ms = None
            if frame.pts is not None and frame.time_base is not None:
                value = float(frame.pts * frame.time_base * 1000)
                if value >= 0 and value <= 9_223_372_036_854_775_807:
                    timestamp_ms = int(value)
            sampled.append(
                SampledVideoFrame(
                    frame_index=frame_index,
                    timestamp_ms=timestamp_ms,
                    width=width,
                    height=height,
                    media_type="image/png",
                    sha256=hashlib.sha256(payload).hexdigest(),
                    content=payload,
                )
            )
            if len(sampled) >= max_sampled_frames:
                break
        if not sampled:
            raise UnsupportedMediaTypeError("Video produced no frames for the sampling policy.")
        return tuple(sampled)
    except UnsupportedMediaTypeError:
        raise
    except Exception as exc:
        raise UnsupportedMediaTypeError(
            "Video decoder failed while sampling frames."
        ) from exc
    finally:
        if container is not None:
            container.close()
        source.seek(original_position)
