"""Process-isolated video sampling with a hard parent-enforced wall-clock timeout."""

from __future__ import annotations

import ctypes
import math
import multiprocessing
import os
import time
from multiprocessing.connection import Connection
from typing import Any, BinaryIO

from bdalpr.storage.ingestion import (
    MediaDecoderUnavailableError,
    UnsupportedMediaTypeError,
)

DEFAULT_VIDEO_DECODE_TIMEOUT_SECONDS = 20.0
DEFAULT_MAX_VIDEO_INPUT_BYTES = 512 * 1024 * 1024
DEFAULT_VIDEO_WORKER_MEMORY_LIMIT_BYTES = 2 * 1024 * 1024 * 1024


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



def _inspection_worker(connection: Connection) -> None:
    """Validate a video's container and first frame in an isolated process."""
    try:
        payload, media_type = connection.recv()
        import io

        from bdalpr.storage.ingestion import _inspect_video

        inspection = _inspect_video(io.BytesIO(payload), media_type)
        connection.send(("ok", inspection))
    except BaseException as exc:
        try:
            connection.send(("error", type(exc).__name__, str(exc)[:500]))
        except (BrokenPipeError, EOFError, OSError):
            pass
    finally:
        connection.close()


def _assign_windows_job(
    process_id: int,
    memory_limit_bytes: int,
) -> tuple[Any, Any] | None:
    """Assign a waiting worker to a kill-on-close Windows Job Object."""
    if os.name != "nt":
        return None

    from ctypes import wintypes

    class IoCounters(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class BasicLimitInformation(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class ExtendedLimitInformation(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimitInformation),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD
    ]
    kernel32.SetInformationJobObject.restype = wintypes.BOOL
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        raise OSError(ctypes.get_last_error(), "CreateJobObjectW failed.")
    process_handle = None
    try:
        limits = ExtendedLimitInformation()
        limits.BasicLimitInformation.LimitFlags = 0x00000100 | 0x00002000
        limits.ProcessMemoryLimit = memory_limit_bytes
        if not kernel32.SetInformationJobObject(
            job, 9, ctypes.byref(limits), ctypes.sizeof(limits)
        ):
            raise OSError(ctypes.get_last_error(), "SetInformationJobObject failed.")
        process_handle = kernel32.OpenProcess(
            0x0100 | 0x0001 | 0x1000, False, process_id
        )
        if not process_handle:
            raise OSError(ctypes.get_last_error(), "OpenProcess failed for decoder worker.")
        if not kernel32.AssignProcessToJobObject(job, process_handle):
            raise OSError(ctypes.get_last_error(), "AssignProcessToJobObject failed.")
        return kernel32, job
    except Exception:
        kernel32.CloseHandle(job)
        raise
    finally:
        if process_handle:
            kernel32.CloseHandle(process_handle)


def _close_windows_job(job: tuple[Any, Any] | None) -> None:
    if job is not None:
        kernel32, handle = job
        kernel32.CloseHandle(handle)


def _run_worker(
    target: Any,
    *,
    message: Any = None,
    timeout_seconds: float = DEFAULT_VIDEO_DECODE_TIMEOUT_SECONDS,
    memory_limit_bytes: int = DEFAULT_VIDEO_WORKER_MEMORY_LIMIT_BYTES,
) -> Any:
    """Run a child process and forcibly terminate it when the deadline expires."""
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise ValueError("timeout_seconds must be a positive finite number.")
    if timeout_seconds <= 0 or not math.isfinite(timeout_seconds):
        raise ValueError("timeout_seconds must be a positive finite number.")

    if type(memory_limit_bytes) is not int or memory_limit_bytes <= 0:
        raise ValueError("memory_limit_bytes must be a positive integer.")
    deadline = time.monotonic() + float(timeout_seconds)
    context = multiprocessing.get_context("spawn")
    parent_connection, child_connection = context.Pipe(duplex=True)
    process = context.Process(target=target, args=(child_connection,), daemon=True)
    windows_job = None
    try:
        process.start()
        child_connection.close()
        try:
            windows_job = _assign_windows_job(process.pid, memory_limit_bytes)
        except OSError as exc:
            raise MediaDecoderWorkerError(
                "Could not apply the Windows decoder memory limit; decoding was blocked."
            ) from exc
        if message is not None:
            try:
                parent_connection.send(message)
            except (BrokenPipeError, EOFError, OSError) as exc:
                process.join(timeout=1)
                raise MediaDecoderWorkerError(
                    "Video decoder process could not receive its bounded input."
                ) from exc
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
        _close_windows_job(windows_job)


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
    On Windows, the worker is assigned to a kill-on-close Job Object with a
    2 GiB default per-process memory ceiling. Other operating systems retain
    timeout isolation but do not enforce this Windows-specific memory limit.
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



def inspect_video_isolated(
    source: BinaryIO,
    media_type: str,
    *,
    timeout_seconds: float = DEFAULT_VIDEO_DECODE_TIMEOUT_SECONDS,
    max_input_bytes: int = DEFAULT_MAX_VIDEO_INPUT_BYTES,
) -> Any:
    """Inspect the first video frame in a spawned worker with bounded input."""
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
        _inspection_worker,
        message=(payload, media_type),
        timeout_seconds=timeout_seconds,
    )
    if not isinstance(result, tuple) or not result:
        raise MediaDecoderWorkerError("Video inspection worker returned an invalid response.")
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
    raise MediaDecoderWorkerError("Video inspection worker returned an invalid response.")
