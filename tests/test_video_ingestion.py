    use_direct_inspector_for_unit_test(monkeypatch)\n    use_direct_inspector_for_unit_test(monkeypatch)\n    use_direct_inspector_for_unit_test(monkeypatch)\n    use_direct_inspector_for_unit_test(monkeypatch)\n    use_direct_inspector_for_unit_test(monkeypatch)\n    use_direct_inspector_for_unit_test(monkeypatch)\n    use_direct_inspector_for_unit_test(monkeypatch)\nfrom __future__ import annotations

import io
import sys
from fractions import Fraction
from types import SimpleNamespace

import pytest

from bdalpr.storage.ingestion import (
    MAX_IMAGE_PIXELS,
    MediaDecoderUnavailableError,
    UnsupportedMediaTypeError,
    inspect_media,
)


class FakeFrame:
    def __init__(self, width: int = 640, height: int = 360) -> None:
        self.width = width
        self.height = height


class FakeStream:
    duration = 125
    time_base = Fraction(1, 25)

    def __init__(self, width: int = 640, height: int = 360) -> None:
        self.codec_context = SimpleNamespace(width=width, height=height)


class FakeContainer:
    def __init__(self, *, format_name: str, streams=None, frame=None) -> None:
        self.format = SimpleNamespace(name=format_name)
        self.streams = SimpleNamespace(video=tuple((FakeStream(),) if streams is None else streams))
        self.duration = None
        self.frame = frame or FakeFrame()
        self.closed = False
        self.decoded_stream = None

    def decode(self, stream):
        self.decoded_stream = stream
        yield self.frame

    def close(self):
        self.closed = True


def use_direct_inspector_for_unit_test(monkeypatch) -> None:
    from bdalpr.storage import video_sampling_isolated as isolated
    from bdalpr.storage.ingestion import _inspect_video

    monkeypatch.setattr(
        isolated,
        "inspect_video_isolated",
        lambda source, media_type, **kwargs: _inspect_video(source, media_type),
    )


def install_fake_av(monkeypatch, container: FakeContainer) -> None:
    monkeypatch.setitem(
        sys.modules,
        "av",
        SimpleNamespace(open=lambda source, mode: container, time_base=1_000_000),
    )


@pytest.mark.parametrize(
    ("media_type", "signature", "format_name"),
    [
        ("video/mp4", b"\x00\x00\x00\x18ftypisom", "mov,mp4,m4a,3gp,3g2,mj2"),
        ("video/x-msvideo", b"RIFF0000AVI ", "avi"),
    ],
)
def test_video_inspection_decodes_first_frame_and_extracts_metadata(
    monkeypatch, media_type, signature, format_name
) -> None:
    container = FakeContainer(format_name=format_name)
    install_fake_av(monkeypatch, container)
    source = io.BytesIO(signature + b"video-payload")

    result = inspect_media(source)

    assert result.media_type == media_type
    assert result.width == 640
    assert result.height == 360
    assert result.duration_ms == 5000
    assert container.decoded_stream is not None
    assert container.closed
    assert source.tell() == 0


def test_video_with_no_video_stream_is_rejected(monkeypatch) -> None:
    container = FakeContainer(format_name="avi", streams=())
    install_fake_av(monkeypatch, container)

    with pytest.raises(UnsupportedMediaTypeError, match="no video stream"):
        inspect_media(io.BytesIO(b"RIFF0000AVI " + b"payload"))
    assert container.closed


def test_video_with_no_decodable_frames_is_rejected(monkeypatch) -> None:
    class EmptyContainer(FakeContainer):
        def decode(self, stream):
            self.decoded_stream = stream
            return iter(())

    container = EmptyContainer(format_name="avi")
    install_fake_av(monkeypatch, container)

    with pytest.raises(UnsupportedMediaTypeError, match="no decodable frames"):
        inspect_media(io.BytesIO(b"RIFF0000AVI " + b"payload"))
    assert container.closed


def test_video_with_oversized_declared_dimensions_is_rejected_before_decode(monkeypatch) -> None:
    stream = FakeStream(width=MAX_IMAGE_PIXELS, height=2)
    container = FakeContainer(format_name="avi", streams=(stream,))
    install_fake_av(monkeypatch, container)

    with pytest.raises(UnsupportedMediaTypeError, match="stream dimensions"):
        inspect_media(io.BytesIO(b"RIFF0000AVI " + b"payload"))
    assert container.decoded_stream is None
    assert container.closed


def test_video_with_oversized_first_frame_is_rejected(monkeypatch) -> None:
    container = FakeContainer(
        format_name="avi",
        frame=FakeFrame(width=MAX_IMAGE_PIXELS, height=2),
    )
    install_fake_av(monkeypatch, container)

    with pytest.raises(UnsupportedMediaTypeError, match="pixel limit"):
        inspect_media(io.BytesIO(b"RIFF0000AVI " + b"payload"))
    assert container.closed


def test_video_container_must_match_detected_signature(monkeypatch) -> None:
    container = FakeContainer(format_name="matroska,webm")
    install_fake_av(monkeypatch, container)

    with pytest.raises(UnsupportedMediaTypeError, match="does not match"):
        inspect_media(io.BytesIO(b"RIFF0000AVI " + b"payload"))
    assert container.closed


def test_video_decoder_is_required_for_video_ingestion(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "av", None)

    with pytest.raises(MediaDecoderUnavailableError, match="PyAV"):
        inspect_media(io.BytesIO(b"RIFF0000AVI " + b"payload"))



def test_inspect_media_uses_isolated_video_worker_and_restores_position(monkeypatch) -> None:
    from bdalpr.storage import video_sampling_isolated as isolated
    from bdalpr.storage.ingestion import MediaInspection

    expected = MediaInspection("video/mp4", width=640, height=360, duration_ms=5000)

    def fake_run_worker(target, *, message, timeout_seconds, **kwargs):
        assert target is isolated._inspection_worker
        assert message == (b"\\x00\\x00\\x00\\x18ftypisomvideo", "video/mp4")
        assert timeout_seconds == isolated.DEFAULT_VIDEO_DECODE_TIMEOUT_SECONDS
        return ("ok", expected)

    monkeypatch.setattr(isolated, "_run_worker", fake_run_worker)
    source = io.BytesIO(b"\\x00\\x00\\x00\\x18ftypisomvideo")

    result = inspect_media(source)

    assert result == expected
    assert source.tell() == 0


def test_isolated_video_inspection_rejects_oversized_input(monkeypatch) -> None:
    from bdalpr.storage.video_sampling_isolated import inspect_video_isolated

    source = io.BytesIO(b"video-payload")
    source.seek(4)
    with pytest.raises(UnsupportedMediaTypeError, match="input-byte limit"):
        inspect_video_isolated(source, "video/mp4", max_input_bytes=5)
    assert source.tell() == 4


def test_isolated_video_inspection_preserves_timeout(monkeypatch) -> None:
    from bdalpr.storage import video_sampling_isolated as isolated

    def timeout(*args, **kwargs):
        raise isolated.MediaDecoderTimeoutError("deadline")

    monkeypatch.setattr(isolated, "_run_worker", timeout)
    with pytest.raises(isolated.MediaDecoderTimeoutError, match="deadline"):
        isolated.inspect_video_isolated(io.BytesIO(b"video"), "video/mp4")
