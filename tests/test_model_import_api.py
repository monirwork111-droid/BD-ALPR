"""Authenticated model ZIP import API tests."""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZIP_DEFLATED, ZipFile

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

import bdalpr.backend.api as api_module
from bdalpr.backend.api import create_app
from bdalpr.backend.database import create_session_factory
from bdalpr.backend.models import Base
from bdalpr.backend.services import BackendService
from bdalpr.hub.model_registry import ModelRegistry

API_TOKEN = "bdalpr-test-api-token-" + ("x" * 40)
AUTH_HEADERS = {"Authorization": f"Bearer {API_TOKEN}"}


def _model_zip(path: Path, *, weights: bytes = b"test-model", extra: dict[str, bytes] | None = None) -> bytes:
    manifest = {
        "schema_version": "1.0",
        "package_id": "vehicle-detector",
        "version": "1.0.0",
        "format": "onnx",
        "architecture": "yolox",
        "runtime": "onnxruntime",
        "weights_path": "weights/model.onnx",
        "weights_sha256": hashlib.sha256(weights).hexdigest(),
        "license_id": "unreviewed-test-license",
        "input_schema": {"width": 640, "height": 640, "layout": "NCHW", "dtype": "float32", "color": "RGB"},
        "output_schema": {"tensor_format": "yolox_decoded", "labels": ["car"]},
        "preprocessing": {"resize": "letterbox", "normalization": "zero_to_one", "letterbox_value": 114},
    }
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
        archive.writestr("weights/model.onnx", weights)
        for name, payload in (extra or {}).items():
            archive.writestr(name, payload)
    return path.read_bytes()


def _request(app, payload: bytes, *, headers: dict[str, str] | None = None) -> httpx.Response:
    async def run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post(
                "/api/v1/models/import",
                content=payload,
                headers=AUTH_HEADERS if headers is None else headers,
            )
    return asyncio.run(run())


@pytest.fixture
def model_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    models_root = tmp_path / "models"
    monkeypatch.setattr(api_module, "get_app_paths", lambda: SimpleNamespace(models=models_root))
    registry = ModelRegistry(models_root / "registry")
    app = create_app(api_token=API_TOKEN, backend_service=service, model_registry=registry)
    yield app, registry, models_root
    engine.dispose()


def test_model_import_streams_verifies_and_registers_package(model_api, tmp_path: Path) -> None:
    app, registry, models_root = model_api
    archive = _model_zip(tmp_path / "model.zip")

    response = _request(app, archive)

    assert response.status_code == 201
    result = response.json()
    assert result["package_id"] == "vehicle-detector"
    assert result["version"] == "1.0.0"
    assert result["integrity_verified"] is True
    assert result["publisher_authenticated"] is False
    assert result["license_approved"] is False
    assert result["inference_runtime_reloaded"] is False
    assert [item.version for item in registry.list_versions("vehicle-detector")] == ["1.0.0"]
    assert not list(models_root.glob("model-import-*"))


def test_model_import_rejects_bad_weights_hash_and_cleans_staging(model_api, tmp_path: Path) -> None:
    app, registry, models_root = model_api
    archive_path = tmp_path / "model.zip"
    _model_zip(archive_path, weights=b"actual")
    # Replace the manifest's expected digest without changing the weights.
    with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as archive:
        manifest = {
            "schema_version": "1.0", "package_id": "vehicle-detector", "version": "1.0.0",
            "format": "onnx", "architecture": "yolox", "runtime": "onnxruntime",
            "weights_path": "weights/model.onnx", "weights_sha256": "0" * 64,
            "license_id": "unreviewed-test-license",
            "input_schema": {"width": 640, "height": 640, "layout": "NCHW", "dtype": "float32", "color": "RGB"},
            "output_schema": {"tensor_format": "yolox_decoded", "labels": ["car"]},
            "preprocessing": {"resize": "letterbox", "normalization": "zero_to_one", "letterbox_value": 114},
        }
        archive.writestr("manifest.json", json.dumps(manifest))
        archive.writestr("weights/model.onnx", b"actual")
    response = _request(app, archive_path.read_bytes())

    assert response.status_code == 422
    assert "SHA-256 mismatch" in response.json()["detail"]
    assert registry.list_versions("vehicle-detector") == ()
    assert not list(models_root.glob("model-import-*"))


def test_model_import_requires_bearer_authentication(model_api, tmp_path: Path) -> None:
    app, _, _ = model_api
    archive = _model_zip(tmp_path / "model.zip")
    response = _request(app, archive, headers={"Content-Type": "application/zip"})
    assert response.status_code == 401


def test_model_import_rejects_unsafe_zip_members(model_api, tmp_path: Path) -> None:
    app, registry, models_root = model_api
    archive_path = tmp_path / "unsafe.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr("../outside.txt", b"escape")
    response = _request(app, archive_path.read_bytes())
    assert response.status_code == 422
    assert registry.list_versions("vehicle-detector") == ()
    assert not (models_root / "outside.txt").exists()
    assert not list(models_root.glob("model-import-*"))


def test_model_import_enforces_actual_streamed_upload_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    service = BackendService(create_session_factory(engine))
    models_root = tmp_path / "models"
    monkeypatch.setattr(api_module, "get_app_paths", lambda: SimpleNamespace(models=models_root))
    app = create_app(api_token=API_TOKEN, backend_service=service, model_registry=ModelRegistry(models_root / "registry"), max_model_package_bytes=16)

    async def chunks():
        yield b"x" * 8
        yield b"x" * 8
        yield b"x" * 8

    async def send():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post("/api/v1/models/import", content=chunks(), headers=AUTH_HEADERS)

    response = asyncio.run(send())
    assert response.status_code == 413
    assert not list(models_root.glob("model-import-*"))
    engine.dispose()
