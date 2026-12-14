from __future__ import annotations

import httpx
import pytest

from bdalpr.desktop.api_client import LocalApiClient, LocalApiError, _chunks, _validate_base_url


def test_base_url_is_restricted_to_loopback_hosts() -> None:
    assert _validate_base_url("http://127.0.0.1:8765/") == "http://127.0.0.1:8765"
    assert _validate_base_url("http://localhost:8765") == "http://localhost:8765"
    for value in (
        "https://example.com",
        "http://192.168.1.10:8765",
        "http://user:secret@127.0.0.1:8765",
        "file:///tmp/api",
        "http://127.0.0.1:8765/proxy-prefix",
    ):
        with pytest.raises(ValueError):
            _validate_base_url(value)


def test_client_sends_bearer_token_and_strict_run_payload(monkeypatch) -> None:
    captured = {}

    class Response:
        is_error = False

        @staticmethod
        def json():
            return {"id": "run-123", "status": "queued"}

    def fake_request(method, url, **kwargs):
        captured.update(method=method, url=url, **kwargs)
        return Response()

    monkeypatch.setattr(httpx, "request", fake_request)
    client = LocalApiClient(token="t" * 40)
    result = client.create_run("asset-456")

    assert result["id"] == "run-123"
    assert captured["method"] == "POST"
    assert captured["url"] == "http://127.0.0.1:8765/api/v1/runs"
    assert captured["headers"]["Authorization"] == f"Bearer {'t' * 40}"
    assert captured["json"] == {
        "asset_id": "asset-456",
        "pipeline_version": "bdalpr-pipeline-v1",
        "metadata": {"source": "desktop"},
    }


def test_upload_streams_file_chunks_and_checks_registered_asset(tmp_path, monkeypatch) -> None:
    media = tmp_path / "frame.jpg"
    source_bytes = b"\xff\xd8\xff" + (b"sample-frame" * 200_000)
    media.write_bytes(source_bytes)
    captured = {}

    class Response:
        is_error = False

        @staticmethod
        def json():
            return {"id": "asset-123", "relative_path": "desktop/frame.jpg"}

    def fake_post(url, **kwargs):
        captured.update(url=url, **kwargs)
        captured["body"] = b"".join(kwargs["content"])
        return Response()

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LocalApiClient(token="s" * 40)
    result = client.upload_asset(media)

    assert result["id"] == "asset-123"
    assert captured["url"] == "http://127.0.0.1:8765/api/v1/assets/upload"
    assert captured["headers"]["Authorization"] == f"Bearer {'s' * 40}"
    assert captured["headers"]["Content-Length"] == str(len(source_bytes))
    assert captured["body"] == source_bytes
    assert captured["params"]["relative_path"].startswith("desktop/")


def test_upload_rejects_unsupported_file_before_network_access(tmp_path) -> None:
    media = tmp_path / "payload.exe"
    media.write_bytes(b"not media")
    client = LocalApiClient(token="x" * 40)
    with pytest.raises(LocalApiError, match="supported image or video"):
        client.upload_asset(media)


def test_process_media_orders_upload_create_execute_and_detail(tmp_path, monkeypatch) -> None:
    media = tmp_path / "frame.png"
    media.write_bytes(b"placeholder")
    client = LocalApiClient(token="z" * 40)
    calls = []

    monkeypatch.setattr(client, "upload_asset", lambda path: calls.append("upload") or {"id": "asset"})
    monkeypatch.setattr(client, "create_run", lambda asset_id: calls.append("create") or {"id": "run"})
    monkeypatch.setattr(client, "execute_run", lambda run_id: calls.append("execute") or {"status": "not_implemented"})
    monkeypatch.setattr(client, "get_run", lambda run_id: calls.append("detail") or {"id": run_id, "stages": []})

    assert client.process_media(media) == {"id": "run", "stages": []}
    assert calls == ["upload", "create", "execute", "detail"]


def test_chunks_reads_in_bounded_blocks(tmp_path) -> None:
    path = tmp_path / "large.bin"
    path.write_bytes(b"a" * 100_000)
    with path.open("rb") as source:
        chunks = list(_chunks(source, chunk_size=4096))
    assert len(chunks) == 25
    assert all(0 < len(chunk) <= 4096 for chunk in chunks)
    assert sum(map(len, chunks)) == 100_000
    assert len(chunks[-1]) == 1696



def test_sample_video_frames_uses_bounded_authenticated_api_path(monkeypatch) -> None:
    client = LocalApiClient(token="v" * 40)
    captured = {}

    def fake_request(method, path, *, payload=None):
        captured.update(method=method, path=path, payload=payload)
        return {"frame_count": 1, "frames": [{"frame_index": 0}]}

    monkeypatch.setattr(client, "_request", fake_request)
    result = client.sample_video_frames(
        "asset/id",
        frame_stride=12,
        max_decoded_frames=240,
        max_sampled_frames=20,
    )

    assert result["frame_count"] == 1
    assert captured == {
        "method": "POST",
        "path": (
            "/api/v1/assets/asset%2Fid/sample-frames?"
            "frame_stride=12&max_decoded_frames=240&max_sampled_frames=20"
        ),
        "payload": None,
    }


def test_sample_video_frames_rejects_unbounded_client_parameters() -> None:
    client = LocalApiClient(token="w" * 40)
    with pytest.raises(ValueError, match="frame_stride"):
        client.sample_video_frames("asset", frame_stride=10001)
    with pytest.raises(ValueError, match="cannot exceed"):
        client.sample_video_frames(
            "asset", max_decoded_frames=10, max_sampled_frames=11
        )


def test_process_video_frames_uploads_before_sampling(monkeypatch, tmp_path) -> None:
    video = tmp_path / "source.mp4"
    video.write_bytes(b"video")
    client = LocalApiClient(token="x" * 40)
    calls = []
    monkeypatch.setattr(
        client,
        "upload_asset",
        lambda path: calls.append(("upload", path)) or {
            "id": "video-asset",
            "media_type": "video/mp4",
        },
    )
    monkeypatch.setattr(
        client,
        "sample_video_frames",
        lambda asset_id: calls.append(("sample", asset_id)) or {
            "source_asset_id": asset_id,
            "frame_count": 2,
            "frames": [],
        },
    )

    result = client.process_video_frames(video)

    assert result["source_asset"]["id"] == "video-asset"
    assert result["frame_count"] == 2
    assert calls == [("upload", video), ("sample", "video-asset")]



def test_get_asset_content_uses_authenticated_loopback_endpoint(monkeypatch) -> None:
    captured = {}

    class Response:
        is_error = False
        headers = {"content-type": "image/png"}
        content = b"png-bytes"

    def fake_get(url, **kwargs):
        captured.update(url=url, **kwargs)
        return Response()

    monkeypatch.setattr(httpx, "get", fake_get)
    client = LocalApiClient(token="p" * 40)

    assert client.get_asset_content("asset/id") == b"png-bytes"
    assert captured["url"] == (
        "http://127.0.0.1:8765/api/v1/assets/asset%2Fid/content"
    )
    assert captured["headers"]["Authorization"] == f"Bearer {'p' * 40}"
    assert captured["trust_env"] is False


def test_get_asset_content_rejects_non_image_response(monkeypatch) -> None:
    class Response:
        is_error = False
        headers = {"content-type": "application/json"}
        content = b"{}"

    monkeypatch.setattr(httpx, "get", lambda *args, **kwargs: Response())
    client = LocalApiClient(token="q" * 40)

    with pytest.raises(LocalApiError, match="did not return an image"):
        client.get_asset_content("asset-1")


def test_model_registry_client_uses_authenticated_endpoints(monkeypatch) -> None:
    client = LocalApiClient(token="m" * 40)
    calls = []
    monkeypatch.setattr(client, "_request", lambda method, path, *, payload=None: calls.append((method, path, payload)) or {"ok": True})
    assert client.list_model_versions("vehicle/model") == {"ok": True}
    assert client.activate_model_version("vehicle/model", "1.0.0") == {"ok": True}
    assert client.rollback_model_version("vehicle/model") == {"ok": True}
    assert calls == [
        ("GET", "/api/v1/models/vehicle%2Fmodel/versions", None),
        ("POST", "/api/v1/models/vehicle%2Fmodel/activate", {"version": "1.0.0"}),
        ("POST", "/api/v1/models/vehicle%2Fmodel/rollback", None),
    ]


def test_model_package_upload_streams_zip_and_validates_response(tmp_path, monkeypatch) -> None:
    package = tmp_path / "model.zip"
    source_bytes = b"PK\\x03\\x04" + (b"model-package" * 100_000)
    package.write_bytes(source_bytes)
    captured = {}

    class Response:
        is_error = False

        @staticmethod
        def json():
            return {"package_id": "vehicle-detector", "version": "1.0.0", "file_hashes": {}}

    def fake_post(url, **kwargs):
        captured.update(url=url, **kwargs)
        captured["body"] = b"".join(kwargs["content"])
        return Response()

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LocalApiClient(token="i" * 40)
    result = client.upload_model_package(package)

    assert result["package_id"] == "vehicle-detector"
    assert captured["url"] == "http://127.0.0.1:8765/api/v1/models/import"
    assert captured["headers"]["Authorization"] == f"Bearer {'i' * 40}"
    assert captured["headers"]["Content-Type"] == "application/zip"
    assert captured["headers"]["Content-Length"] == str(len(source_bytes))
    assert captured["body"] == source_bytes
    assert captured["trust_env"] is False


def test_model_package_upload_rejects_non_zip_before_network_access(tmp_path) -> None:
    package = tmp_path / "model.tar"
    package.write_bytes(b"archive")
    client = LocalApiClient(token="j" * 40)
    with pytest.raises(LocalApiError, match="regular ZIP"):
        client.upload_model_package(package)


def test_publisher_key_client_inspects_and_trusts_only_confirmed_fingerprint(monkeypatch) -> None:
    calls = []
    client = LocalApiClient(token="p" * 40)

    def fake_request(method, path, *, payload=None):
        calls.append((method, path, payload))
        return {"key_id": "a" * 64, "trusted": False}

    monkeypatch.setattr(client, "_request", fake_request)
    pem = b"-----BEGIN PUBLIC KEY-----\\nexample\\n-----END PUBLIC KEY-----"
    inspected = client.inspect_publisher_key("publisher-one", pem)
    trusted = client.trust_publisher_key("publisher-one", pem, inspected["key_id"])

    assert trusted["key_id"] == "a" * 64
    assert calls[0] == (
        "POST",
        "/api/v1/models/publishers/inspect",
        {"publisher_id": "publisher-one", "public_key_pem": pem.decode("ascii")},
    )
    assert calls[1][0:2] == ("POST", "/api/v1/models/publishers/trust")
    assert calls[1][2]["expected_key_id"] == "a" * 64
    assert calls[1][2]["confirmed"] is True


def test_publisher_key_client_rejects_oversized_or_non_ascii_key() -> None:
    client = LocalApiClient(token="q" * 40)
    with pytest.raises(LocalApiError, match="16 KiB"):
        client.inspect_publisher_key("publisher-one", b"x" * (16 * 1024 + 1))
    with pytest.raises(LocalApiError, match="ASCII PEM"):
        client.trust_publisher_key("publisher-one", b"\\xff", "a" * 64)



def test_model_license_evidence_upload_streams_document_and_returns_server_digest(tmp_path, monkeypatch) -> None:
    document = tmp_path / "license.pdf"
    payload = b"%PDF-1.7\nlicense terms\n"
    document.write_bytes(payload)
    captured = {}

    class Response:
        is_error = False

        @staticmethod
        def json():
            return {
                "evidence_reference": "license-evidence://sha256/" + ("a" * 64) + ".pdf",
                "evidence_sha256": "a" * 64,
                "size_bytes": len(payload),
                "media_type": "application/pdf",
            }

    def fake_post(url, **kwargs):
        captured.update(url=url, **kwargs)
        captured["body"] = b"".join(kwargs["content"])
        return Response()

    monkeypatch.setattr(httpx, "post", fake_post)
    client = LocalApiClient(token="k" * 40)
    result = client.upload_model_license_evidence("vehicle/detector", "1.0.0", document)

    assert result["evidence_sha256"] == "a" * 64
    assert captured["url"] == (
        "http://127.0.0.1:8765/api/v1/models/vehicle%2Fdetector/1.0.0/license-evidence/document"
    )
    assert captured["headers"]["Content-Type"] == "application/pdf"
    assert captured["headers"]["Content-Length"] == str(len(payload))
    assert captured["body"] == payload
    assert captured["trust_env"] is False


def test_model_license_evidence_upload_rejects_unsupported_files(tmp_path) -> None:
    document = tmp_path / "license.doc"
    document.write_bytes(b"legacy document")
    client = LocalApiClient(token="l" * 40)
    with pytest.raises(LocalApiError, match="PDF, UTF-8 TXT, PNG or JPEG"):
        client.upload_model_license_evidence("vehicle-detector", "1.0.0", document)
