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
