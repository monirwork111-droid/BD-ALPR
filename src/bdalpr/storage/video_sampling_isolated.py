"""Process-isolated video sampling with a hard parent-enforced wall-clock timeout."""

from __future__ import annotations

import multiprocessing
import time
import time
from multiprocessing.connection import Connection
from typing import Any, BinaryIO

from bdalpr.storage.ingestion import (
    MediaDecoderUnavailableError,
    UnsupportedMediaTypeError,
)

DEFAULT_VIDEO_DECODE_TIMEOUT_SECONDS = 20.0
DEFAULT_MAX_VIDEO_INPUT_BYTES = 512 * 1024 * 1024


class MediaDecoderTimeoutError(TimeoutError):
    """Raised when the isolated video decoder exceeds its wall-clock budget."""


class MediaDecoderWorkerError(RuntimeError):
    """Raised when an isolated decoder exits without a valid result."""


def _decoder_worker(connection: Connection) -> None:
    """Wait for bounded input, decode it, and return only serialized frame results."""
    try:
        payload, media_type, options = connection.recv()
        import io

        from bdalpr.storage.video_sampling import sample_video_frames

        frames = sample_video_frames(io.BytesIO(payload), media_type, **options)
        connection.send(("ok", frames))
    except BaseException as exc:
        try:
            connection.send(("error", type(exc).__name__, str(exc)[:500]))
        except (BrokenPipeError, EOFError, OSError):
            pass
    finally:
        connection.close()


def _run_worker(
    target: Any,
    *,
    message: Any = None,
    timeout_seconds: float = DEFAULT_VIDEO_DECODE_TIMEOUT_SECONDS,
) -> Any:
    """Run a child process and forcibly terminate it when the deadline expires."""
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise ValueError("timeout_seconds must be a positive finite number.")
    if timeout_seconds <= 0 or timeout_seconds == float("inf") or timeout_seconds != timeout_seconds:
        raise ValueError("timeout_seconds must be a positive finite number.")

    deadline = time.monotonic() + float(timeout_seconds)
    deadline = time.monotonic() + float(timeout_seconds)
    context = multiprocessing.get_context("spawn")
    parent_connection, child_connection = context.Pipe(duplex=True)
    process = context.Process(target=target, args=(child_connection,), daemon=True)
    try:
        process.start()
        child_connection.close()
        if message is not None:
            parent_connection.send(message)
        remaining = max(0.0, deadline - time.monotonic())
        if not parent_connection.poll(remaining):
            process.terminate()
            process.join(timeout=3)
            if process.is_alive():
                process.kill()
                process.join(timeout=3)
            raise MediaDecoderTimeoutError(
                "Video decoding exceeded the configured wall-clock timeout; "
                "the isolated decoder process was terminated."
            )
        try:
            result = parent_connection.recv()
        except (EOFError, OSError) as exc:
            process.join(timeout=1)
            raise MediaDecoderWorkerError(
                "Video decoder process exited without returning a result."
            ) from exc
        process.join(timeout=3)
        if process.is_alive():
            process.terminate()
            process.join(timeout=3)
        return result
    finally:
        parent_connection.close()
        try:
            child_connection.close()
        except OSError:
            pass
        if process.pid is not None:
            if process.is_alive():
                process.terminate()
                process.join(timeout=3)
            if process.is_alive():
                process.kill()
                process.join(timeout=3)
            process.close()


def sample_video_frames_isolated(
    source: BinaryIO,
    media_type: str,
    *,
    frame_stride: int,
    max_decoded_frames: int,
    max_sampled_frames: int,
    timeout_seconds: float = DEFAULT_VIDEO_DECODE_TIMEOUT_SECONDS,
    max_input_bytes: int = DEFAULT_MAX_VIDEO_INPUT_BYTES,
) -> tuple[Any, ...]:
    """Sample video in a spawned process with bounded input and a hard timeout.

    The parent retains the source stream and restores its original position.
    The child receives an immutable byte snapshot and cannot block the API
    worker indefinitely; the parent terminates it when the deadline expires.
    This does not yet impose a hard codec-memory limit on the child process.
    """
    if type(max_input_bytes) is not int or max_input_bytes <= 0:
        raise ValueError("max_input_bytes must be a positive integer.")
    try:
        original_position = source.tell()
        source.seek(original_position)
        payload = source.read(max_input_bytes + 1)
    except (AttributeError, OSError) as exc:
        raise ValueError("Video source must be a seekable binary stream.") from exc
    finally:
        if "original_position" in locals():
            source.seek(original_position)
    if len(payload) > max_input_bytes:
        raise UnsupportedMediaTypeError(
            "Video source exceeds the isolated decoder input-byte limit."
        )

    result = _run_worker(
        _decoder_worker,
        message=(
            payload,
            media_type,
            {
                "frame_stride": frame_stride,
                "max_decoded_frames": max_decoded_frames,
                "max_sampled_frames": max_sampled_frames,
            },
        ),
        timeout_seconds=timeout_seconds,
    )
    if not isinstance(result, tuple) or not result:
        raise MediaDecoderWorkerError("Video decoder returned an invalid response.")
    if result[0] == "ok" and len(result) == 2:
        return result[1]
    if result[0] == "error" and len(result) == 3:
        name, detail = result[1], result[2]
        if name == "UnsupportedMediaTypeError":
            raise UnsupportedMediaTypeError(detail)
        if name == "MediaDecoderUnavailableError":
            raise MediaDecoderUnavailableError(detail)
        if name == "ValueError":
            raise ValueError(detail)
        raise MediaDecoderWorkerError(f"{name}: {detail}")
    raise MediaDecoderWorkerError("Video decoder returned an invalid response.")
