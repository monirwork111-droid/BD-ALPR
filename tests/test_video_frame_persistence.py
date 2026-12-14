from __future__ import annotations

import hashlib
import io
from types import SimpleNamespace
from uuid import uuid4

import pytest
from PIL import Image

from bdalpr.storage.asset_store import AssetStore, AssetSizeLimitError
from bdalpr.storage.video_frame_persistence import VideoFramePersistenceService
from bdalpr.storage.video_sampling import SampledVideoFrame


def png_frame(index: int = 0, timestamp_ms: int | None = 0) -> SampledVideoFrame:
    output = io.BytesIO()
    Image.new("RGB", (16, 12), (index, 20, 30)).save(output, format="PNG")
    content = output.getvalue()
    return SampledVideoFrame(
        frame_index=index,
        timestamp_ms=timestamp_ms,
        width=16,
        height=12,
        media_type="image/png",
        sha256=hashlib.sha256(content).hexdigest(),
        content=content,
    )


class FakeBackend:
    def __init__(self) -> None:
        self.assets = {}
        self.fail = False

    def register_asset(self, **kwargs):
        if self.fail:
            raise RuntimeError("database unavailable")
        existing = self.assets.get(kwargs["sha256"])
        if existing is not None:
            assert existing.relative_path == kwargs["relative_path"]
            return existing
        asset = SimpleNamespace(**kwargs, id=uuid4())
        self.assets[kwargs["sha256"]] = asset
        return asset


def test_persists_frames_with_source_provenance_and_is_idempotent(tmp_path) -> None:
    source_id = uuid4()
    frame = png_frame(3, 120)
    store = AssetStore(tmp_path / "assets")
    backend = FakeBackend()
    service = VideoFramePersistenceService(store, backend)

    sampling = {
        "frame_stride": 15,
        "max_decoded_frames": 300,
        "max_sampled_frames": 20,
        "source_sha256": "a" * 64,
    }
    first = service.persist(source_id, (frame,), sampling_metadata=sampling)
    second = service.persist(source_id, (frame,), sampling_metadata=sampling)

    assert len(first) == len(second) == 1
    assert first[0].stored == second[0].stored
    assert first[0].asset.id == second[0].asset.id
    assert first[0].stored.relative_path.endswith(f"frame-{frame.sha256}.png")
    assert first[0].asset.metadata["asset_kind"] == "derived_video_frame"
    assert first[0].asset.metadata["source_asset_id"] == str(source_id)
    assert first[0].asset.metadata["frame_index"] == 3
    assert first[0].asset.metadata["timestamp_ms"] == 120
    assert first[0].asset.metadata["sampling"] == sampling


def test_persists_frames_in_order_and_rejects_duplicate_indices(tmp_path) -> None:
    service = VideoFramePersistenceService(AssetStore(tmp_path / "assets"), FakeBackend())
    source_id = uuid4()
    result = service.persist(source_id, (png_frame(1), png_frame(4)))
    assert [item.frame_index for item in result] == [1, 4]

    with pytest.raises(ValueError, match="strictly increasing"):
        service.persist(source_id, (png_frame(4), png_frame(4)))


def test_rejects_content_hash_mismatch_without_writing(tmp_path) -> None:
    service = VideoFramePersistenceService(AssetStore(tmp_path / "assets"), FakeBackend())
    frame = png_frame()
    invalid = SampledVideoFrame(
        **{**frame.__dict__, "sha256": "0" * 64}
    )

    with pytest.raises(ValueError, match="SHA-256"):
        service.persist(uuid4(), (invalid,))
    assert not (tmp_path / "assets").exists()


def test_total_derived_size_limit_is_enforced_before_write(tmp_path) -> None:
    service = VideoFramePersistenceService(AssetStore(tmp_path / "assets"), FakeBackend())
    frame = png_frame()

    with pytest.raises(AssetSizeLimitError, match="Derived video frames"):
        service.persist(uuid4(), (frame,), max_total_bytes=len(frame.content) - 1)
    assert not (tmp_path / "assets").exists()


def test_database_failure_removes_newly_written_frame(tmp_path) -> None:
    store = AssetStore(tmp_path / "assets")
    backend = FakeBackend()
    backend.fail = True
    service = VideoFramePersistenceService(store, backend)
    frame = png_frame()

    with pytest.raises(RuntimeError, match="database unavailable"):
        service.persist(uuid4(), (frame,))

    assert store.scan().files == ()
    assert store.scan().temporary_paths == ()



def test_identical_frame_bytes_share_one_immutable_asset(tmp_path) -> None:
    service = VideoFramePersistenceService(AssetStore(tmp_path / "assets"), FakeBackend())
    source_id = uuid4()
    original = png_frame(2, 80)
    repeated = SampledVideoFrame(
        frame_index=9,
        timestamp_ms=360,
        width=original.width,
        height=original.height,
        media_type=original.media_type,
        sha256=original.sha256,
        content=original.content,
    )

    result = service.persist(source_id, (original, repeated))

    assert result[0].stored.relative_path == result[1].stored.relative_path
    assert result[0].asset.id == result[1].asset.id
    assert result[0].frame_index == 2
    assert result[1].frame_index == 9



def test_rejects_invalid_sampling_provenance_before_writing(tmp_path) -> None:
    service = VideoFramePersistenceService(AssetStore(tmp_path / "assets"), FakeBackend())
    with pytest.raises(ValueError, match="positive"):
        service.persist(uuid4(), (png_frame(),), sampling_metadata={"frame_stride": 0})
    assert not (tmp_path / "assets").exists()
