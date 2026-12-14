from __future__ import annotations

import io
import time

import pytest

from bdalpr.storage.ingestion import UnsupportedMediaTypeError
from bdalpr.storage.video_sampling_isolated import (
    MediaDecoderTimeoutError,
    _run_worker,
    sample_video_frames_isolated,
)


def _return_worker(connection) -> None:
    connection.send(("ok", "worker-result"))
    connection.close()


def _sleep_worker(connection) -> None:
    time.sleep(5)
    connection.send(("ok", "too-late"))
    connection.close()


def test_isolated_worker_returns_child_result() -> None:
    assert _run_worker(_return_worker, timeout_seconds=5) == ("ok", "worker-result")


def test_isolated_worker_is_terminated_after_deadline() -> None:
    started = time.monotonic()
    with pytest.raises(MediaDecoderTimeoutError, match="wall-clock timeout"):
        _run_worker(_sleep_worker, timeout_seconds=0.25)
    assert time.monotonic() - started < 5


def test_isolated_sampling_rejects_oversized_input_and_restores_position() -> None:
    source = io.BytesIO(b"video-payload")
    source.seek(3)
    with pytest.raises(UnsupportedMediaTypeError, match="input-byte limit"):
        sample_video_frames_isolated(
            source,
            "video/mp4",
            frame_stride=1,
            max_decoded_frames=10,
            max_sampled_frames=2,
            max_input_bytes=4,
        )
    assert source.tell() == 3
