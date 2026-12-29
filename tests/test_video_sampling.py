from __future__ import annotations

import hashlib
import io
import sys
from fractions import Fraction
from types import SimpleNamespace

import pytest

from bdalpr.storage.ingestion import MAX_IMAGE_PIXELS, UnsupportedMediaTypeError
from bdalpr.storage.video_sampling import sample_video_frames


class FakeImage:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload
        self.closed = False

    def save(self, output, format: str, optimize: bool = False) -> None:
        assert format == "PNG"
        output.write(self.payload)

    def close(self) -> None:
        self.closed = True


class FakeFrame:
    def __init__(self, index: int, width: int = 640, height: int = 360) -> None:
        self.width = width
        self.height = height
        self.pts = index * 40
        self.time_base = Fraction(1, 1000)

    def to_image(self):
        return FakeImage(f"png-frame-{self.pts}".encode())


class FakeStream:
    codec_context = SimpleNamespace(width=640, height=360)


class FakeContainer:
    format = SimpleNamespace(name="avi")

    def __init__(self, frames) -> None:
        self.streams = SimpleNamespace(video=(FakeStream(),))
        self.frames = frames
        self.closed = False
        self.decoded = 0

    def decode(self, stream):
        for frame in self.frames:
            self.decoded += 1
            yield frame

    def close(self):
        self.closed = True


def install_av(monkeypatch, container) -> None:
    monkeypatch.setitem(
        sys.modules,
        "av",
        SimpleNamespace(open=lambda source, mode: container),
    )


def video_source() -> io.BytesIO:
    return io.BytesIO(b"RIFF0000AVI " + b"payload")


def test_sampling_is_deterministic_and_includes_index_timestamp_hash(monkeypatch) -> None:
    frames = [FakeFrame(i) for i in range(8)]
    first_container = FakeContainer(frames)
    install_av(monkeypatch, first_container)
    source = video_source()
    source.seek(4)

    first = sample_video_frames(
        source, "video/x-msvideo", frame_stride=2, max_decoded_frames=8
    )

    assert [frame.frame_index for frame in first] == [0, 2, 4, 6]
    assert [frame.timestamp_ms for frame in first] == [0, 80, 160, 240]
    assert all(frame.media_type == "image/png" for frame in first)
    assert all(
        frame.sha256 == hashlib.sha256(frame.content).hexdigest() for frame in first
    )
    assert source.tell() == 4
    assert first_container.closed
    assert first_container.streams.video[0].codec_context.thread_count == 1

    second_container = FakeContainer(frames)
    install_av(monkeypatch, second_container)
    second = sample_video_frames(
        video_source(), "video/x-msvideo", frame_stride=2, max_decoded_frames=8
    )
    assert [(f.frame_index, f.sha256) for f in first] == [
        (f.frame_index, f.sha256) for f in second
    ]


def test_sampling_enforces_decoded_and_selected_frame_bounds(monkeypatch) -> None:
    container = FakeContainer([FakeFrame(i) for i in range(100)])
    install_av(monkeypatch, container)

    result = sample_video_frames(
        video_source(),
        "video/x-msvideo",
        frame_stride=1,
        max_decoded_frames=7,
        max_sampled_frames=3,
    )

    assert [frame.frame_index for frame in result] == [0, 1, 2]
    assert container.decoded == 3
    assert len(result) == 3


def test_sampling_rejects_oversized_decoded_frame_and_closes(monkeypatch) -> None:
    container = FakeContainer([FakeFrame(0, MAX_IMAGE_PIXELS, 2)])
    install_av(monkeypatch, container)

    with pytest.raises(UnsupportedMediaTypeError, match="pixel limit"):
        sample_video_frames(video_source(), "video/x-msvideo")
    assert container.closed


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"frame_stride": 0}, "frame_stride"),
        ({"max_decoded_frames": True}, "max_decoded_frames"),
        ({"max_sampled_frames": 31, "max_decoded_frames": 30}, "cannot exceed"),
        ({"max_total_output_bytes": True}, "max_total_output_bytes"),
    ],
)
def test_sampling_rejects_invalid_limits(kwargs, message) -> None:
    with pytest.raises(ValueError, match=message):
        sample_video_frames(video_source(), "video/x-msvideo", **kwargs)


def test_sampling_rejects_unsupported_media_type() -> None:
    with pytest.raises(ValueError, match="supported AVI or MP4"):
        sample_video_frames(video_source(), "video/webm")


def test_sampling_rejects_video_without_decodable_frames(monkeypatch) -> None:
    container = FakeContainer([])
    install_av(monkeypatch, container)

    with pytest.raises(UnsupportedMediaTypeError, match="no frames"):
        sample_video_frames(video_source(), "video/x-msvideo")
    assert container.closed



def test_sampling_enforces_cumulative_png_output_byte_limit(monkeypatch) -> None:
    container = FakeContainer([FakeFrame(0), FakeFrame(1)])
    install_av(monkeypatch, container)

    with pytest.raises(UnsupportedMediaTypeError, match="output-byte limit"):
        sample_video_frames(
            video_source(),
            "video/x-msvideo",
            frame_stride=1,
            max_sampled_frames=2,
            max_total_output_bytes=15,
        )

    assert container.closed



def test_sampling_closes_each_pillow_frame_after_encoding(monkeypatch) -> None:
    images = [FakeImage(b"first-png"), FakeImage(b"second-png")]

    class TrackingFrame(FakeFrame):
        def __init__(self, index: int, image: FakeImage) -> None:
            super().__init__(index)
            self.image = image

        def to_image(self):
            return self.image

    container = FakeContainer(
        [TrackingFrame(0, images[0]), TrackingFrame(1, images[1])]
    )
    install_av(monkeypatch, container)

    result = sample_video_frames(
        video_source(), "video/x-msvideo", frame_stride=1, max_sampled_frames=2
    )

    assert len(result) == 2
    assert all(image.closed for image in images)


def test_sampling_closes_pillow_frame_when_png_encoding_fails(monkeypatch) -> None:
    class BrokenImage(FakeImage):
        def save(self, output, format: str, optimize: bool = False) -> None:
            raise OSError("simulated encoder failure")

    image = BrokenImage(b"unused")
    frame = FakeFrame(0)
    frame.to_image = lambda: image
    container = FakeContainer([frame])
    install_av(monkeypatch, container)

    with pytest.raises(UnsupportedMediaTypeError, match="decoder failed"):
        sample_video_frames(video_source(), "video/x-msvideo")

    assert image.closed
    assert container.closed


def test_default_sample_limit_adapts_to_smaller_decode_budget(monkeypatch) -> None:
    container = FakeContainer([FakeFrame(i) for i in range(20)])
    install_av(monkeypatch, container)

    result = sample_video_frames(
        video_source(), "video/x-msvideo", frame_stride=1, max_decoded_frames=10
    )

    assert len(result) == 10
    assert container.decoded == 10
