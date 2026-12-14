"""Authenticated model ZIP import API tests."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZIP_DEFLATED, ZipFile

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import bdalpr.backend.api as api_module
from bdalpr.backend.api import create_app
from bdalpr.backend.database import create_session_factory
from bdalpr.backend.models import Base
from bdalpr.backend.services import BackendService
from bdalpr.hub.model_package import verify_model_package
from bdalpr.hub.model_registry import ModelRegistry
from bdalpr.hub.publisher_trust import SIGNATURE_FILENAME, signature_message

API_TOKEN = "bdalpr-test-api-token-" + ("x" * 40)
AUTH_HEADERS = {"Authorization": f"Bearer {API_TOKEN}"}


def _model_zip(path: Path, private_key: Ed25519PrivateKey, *, weights: bytes = b"test-model") -> bytes:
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
    manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    staging = path.parent / f"{path.stem}-staging"
    (staging / "weights").mkdir(parents=True)
    (staging / "manifest.json").write_bytes(manifest_bytes)
    (staging / "weights" / "model.onnx").write_bytes(weights)
    verified = verify_model_package(staging)
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key_id = hashlib.sha256(public_key).hexdigest()
    signature = private_key.sign(signature_message(verified, "test-publisher", key_id))
    envelope = {
        "algorithm": "Ed25519",
        "publisher_id": "test-publisher",
        "key_id": key_id,
        "signature": base64.b64encode(signature).decode("ascii"),
    }
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", manifest_bytes)
        archive.writestr("weights/model.onnx", weights)
        archive.writestr(SIGNATURE_FILENAME, json.dumps(envelope))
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
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key_id = hashlib.sha256(public_key).hexdigest()
    trusted_dir = models_root / "trusted_publishers"
    trusted_dir.mkdir(parents=True)
    (trusted_dir / f"{key_id}.json").write_text(
        json.dumps({
            "algorithm": "Ed25519",
            "publisher_id": "test-publisher",
            "key_id": key_id,
            "public_key": base64.b64encode(public_key).decode("ascii"),
        }),
        encoding="utf-8",
    )
    registry = ModelRegistry(
        models_root / "registry",
        trusted_publishers_dir=trusted_dir,
        require_signatures=True,
    )
    app = create_app(api_token=API_TOKEN, backend_service=service, model_registry=registry)
    yield app, registry, models_root, private_key
    engine.dispose()


def test_model_import_streams_verifies_and_registers_package(model_api, tmp_path: Path) -> None:
    app, registry, models_root, private_key = model_api
    archive = _model_zip(tmp_path / "model.zip", private_key)

    response = _request(app, archive)

    assert response.status_code == 201
    result = response.json()
    assert result["package_id"] == "vehicle-detector"
    assert result["version"] == "1.0.0"
    assert result["integrity_verified"] is True
    assert result["publisher_authenticated"] is True
    assert result["publisher_id"] == "test-publisher"
    assert result["license_approved"] is False
    assert result["inference_runtime_reloaded"] is False
    assert [item.version for item in registry.list_versions("vehicle-detector")] == ["1.0.0"]
    assert not list(models_root.glob("model-import-*"))


def test_model_import_rejects_bad_weights_hash_and_cleans_staging(model_api, tmp_path: Path) -> None:
    app, registry, models_root, private_key = model_api
    archive_path = tmp_path / "model.zip"
    _model_zip(archive_path, private_key, weights=b"actual")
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
    app, _, _, private_key = model_api
    archive = _model_zip(tmp_path / "model.zip", private_key)
    response = _request(app, archive, headers={"Content-Type": "application/zip"})
    assert response.status_code == 401


def test_model_import_rejects_unsafe_zip_members(model_api, tmp_path: Path) -> None:
    app, registry, models_root, _ = model_api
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


def test_model_import_rejects_untrusted_publisher_key(model_api, tmp_path: Path) -> None:
    app, registry, models_root, _ = model_api
    foreign_key = Ed25519PrivateKey.generate()
    archive = _model_zip(tmp_path / "foreign.zip", foreign_key)
    response = _request(app, archive)
    assert response.status_code == 422
    assert "not trusted" in response.json()["detail"]
    assert registry.list_versions("vehicle-detector") == ()
    assert not list(models_root.glob("model-import-*"))


def test_registry_activation_rechecks_publisher_signature(model_api, tmp_path: Path) -> None:
    app, registry, models_root, private_key = model_api
    response = _request(app, _model_zip(tmp_path / "signed.zip", private_key))
    assert response.status_code == 201
    signature_path = (
        models_root / "registry" / "packages" / "vehicle-detector" / "1.0.0" / SIGNATURE_FILENAME
    )
    signature_path.write_text("tampered", encoding="utf-8")
    from bdalpr.hub.model_registry import ModelRegistryError

    with pytest.raises(ModelRegistryError, match="signature verification failed"):
        registry.activate("vehicle-detector", "1.0.0")


def _json_request(app, path: str, payload: dict, *, headers: dict[str, str] | None = None) -> httpx.Response:
    async def run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post(path, json=payload, headers=AUTH_HEADERS if headers is None else headers)
    return asyncio.run(run())


def test_publisher_key_inspection_requires_fingerprint_confirmation_before_trust(model_api) -> None:
    app, _, models_root, _ = model_api
    foreign_key = Ed25519PrivateKey.generate()
    public_pem = foreign_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    inspect = _json_request(
        app,
        "/api/v1/models/publishers/inspect",
        {"publisher_id": "external-publisher", "public_key_pem": public_pem},
    )
    assert inspect.status_code == 200
    inspected = inspect.json()
    assert inspected["algorithm"] == "Ed25519"
    assert inspected["trusted"] is False
    assert len(inspected["key_id"]) == 64

    denied = _json_request(
        app,
        "/api/v1/models/publishers/trust",
        {
            "publisher_id": "external-publisher",
            "public_key_pem": public_pem,
            "expected_key_id": inspected["key_id"],
            "confirmed": False,
        },
    )
    assert denied.status_code == 400

    trusted = _json_request(
        app,
        "/api/v1/models/publishers/trust",
        {
            "publisher_id": "external-publisher",
            "public_key_pem": public_pem,
            "expected_key_id": inspected["key_id"],
            "confirmed": True,
        },
    )
    assert trusted.status_code == 201
    assert trusted.json()["trusted"] is True
    assert (models_root / "trusted_publishers" / f"{inspected['key_id']}.json").is_file()


def test_publisher_key_trust_rejects_fingerprint_mismatch(model_api) -> None:
    app, _, models_root, _ = model_api
    foreign_key = Ed25519PrivateKey.generate()
    public_pem = foreign_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    expected_key_id = hashlib.sha256(
        foreign_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
    ).hexdigest()
    response = _json_request(
        app,
        "/api/v1/models/publishers/trust",
        {
            "publisher_id": "external-publisher",
            "public_key_pem": public_pem,
            "expected_key_id": "0" * 64,
            "confirmed": True,
        },
    )
    assert response.status_code == 422
    assert not (models_root / "trusted_publishers" / f"{expected_key_id}.json").exists()




def _upload_license_evidence(app, package_id: str, version: str, document: bytes) -> dict:
    async def run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/v1/models/{package_id}/{version}/license-evidence/document",
                content=document,
                headers={**AUTH_HEADERS, "Content-Type": "application/pdf"},
            )
            assert response.status_code == 201, response.text
            return response.json()
    return asyncio.run(run())

def test_license_evidence_requires_independent_approval_before_activation(model_api, tmp_path: Path) -> None:
    app, registry, _, private_key = model_api
    imported = _request(app, _model_zip(tmp_path / "license-gated.zip", private_key))
    assert imported.status_code == 201

    blocked = _json_request(
        app,
        "/api/v1/models/vehicle-detector/activate",
        {"version": "1.0.0"},
    )
    assert blocked.status_code == 409
    assert "approved license evidence" in blocked.json()["detail"]

    uploaded = _upload_license_evidence(
        app,
        "vehicle-detector",
        "1.0.0",
        b"%PDF-1.7\nSigned test license evidence\n%%EOF\n",
    )
    evidence = _json_request(
        app,
        "/api/v1/models/vehicle-detector/1.0.0/license-evidence",
        {
            "license_id": "unreviewed-test-license",
            "license_name": "Test License",
            "license_url": "https://licenses.example.test/model",
            "rights_summary": "Allows commercial use and redistribution of this test model package.",
            "commercial_use_allowed": True,
            "redistribution_allowed": True,
            "attribution_required": False,
            "evidence_reference": uploaded["evidence_reference"],
            "evidence_sha256": uploaded["evidence_sha256"],
            "submitted_by": "submitter-01",
        },
    )
    assert evidence.status_code == 201
    assert evidence.json()["status"] == "pending"

    self_review = _json_request(
        app,
        "/api/v1/models/vehicle-detector/1.0.0/license-review",
        {"decision": "approved", "reviewer_id": "submitter-01", "comment": "I reviewed my own evidence."},
    )
    assert self_review.status_code == 409

    approved = _json_request(
        app,
        "/api/v1/models/vehicle-detector/1.0.0/license-review",
        {"decision": "approved", "reviewer_id": "independent-reviewer", "comment": "Rights evidence reviewed and accepted."},
    )
    assert approved.status_code == 200
    assert approved.json()["license_approved"] is True
    assert approved.json()["reviewed_by"] == "independent-reviewer"

    activated = _json_request(
        app,
        "/api/v1/models/vehicle-detector/activate",
        {"version": "1.0.0"},
    )
    assert activated.status_code == 200
    assert activated.json()["active_version"] == "1.0.0"
    assert activated.json()["inference_runtime_reloaded"] is False


def test_license_evidence_must_match_signed_manifest_license_id(model_api, tmp_path: Path) -> None:
    app, _, _, private_key = model_api
    imported = _request(app, _model_zip(tmp_path / "license-mismatch.zip", private_key))
    assert imported.status_code == 201
    response = _json_request(
        app,
        "/api/v1/models/vehicle-detector/1.0.0/license-evidence",
        {
            "license_id": "different-license",
            "license_name": "Different License",
            "license_url": "https://licenses.example.test/other",
            "rights_summary": "This declaration intentionally does not match the signed manifest license identifier.",
            "commercial_use_allowed": True,
            "redistribution_allowed": True,
            "attribution_required": False,
            "evidence_reference": "https://evidence.example.test/proof.pdf",
            "evidence_sha256": "b" * 64,
            "submitted_by": "submitter-02",
        },
    )
    assert response.status_code == 409



def test_license_evidence_upload_computes_digest_and_serves_verified_document(model_api, tmp_path: Path) -> None:
    app, _, models_root, private_key = model_api
    imported = _request(app, _model_zip(tmp_path / "evidence-model.zip", private_key))
    assert imported.status_code == 201
    document = b"%PDF-1.7\nBD-ALPR license evidence fixture\n%%EOF\n"

    async def upload_and_download():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            uploaded = await client.post(
                "/api/v1/models/vehicle-detector/1.0.0/license-evidence/document",
                content=document,
                headers={**AUTH_HEADERS, "Content-Type": "application/pdf"},
            )
            assert uploaded.status_code == 201, uploaded.text
            details = uploaded.json()
            expected = hashlib.sha256(document).hexdigest()
            assert details["evidence_sha256"] == expected
            assert details["evidence_reference"] == f"license-evidence://sha256/{expected}.pdf"
            assert details["size_bytes"] == len(document)
            filename = f"{expected}.pdf"
            downloaded = await client.get(
                f"/api/v1/models/license-evidence/{filename}",
                headers=AUTH_HEADERS,
            )
            assert downloaded.status_code == 200
            assert downloaded.content == document
            denied = await client.get(f"/api/v1/models/license-evidence/{filename}")
            assert denied.status_code == 401
            return details

    details = asyncio.run(upload_and_download())
    stored = models_root / "license_evidence" / details["evidence_reference"].rsplit("/", 1)[-1]
    assert stored.read_bytes() == document


def test_license_evidence_upload_rejects_invalid_signature_and_unknown_version(model_api, tmp_path: Path) -> None:
    app, _, _, private_key = model_api
    imported = _request(app, _model_zip(tmp_path / "bad-evidence-model.zip", private_key))
    assert imported.status_code == 201

    async def send(path: str, body: bytes, content_type: str):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post(
                path,
                content=body,
                headers={**AUTH_HEADERS, "Content-Type": content_type},
            )

    invalid = asyncio.run(send(
        "/api/v1/models/vehicle-detector/1.0.0/license-evidence/document",
        b"not really a PDF",
        "application/pdf",
    ))
    assert invalid.status_code == 415
    missing = asyncio.run(send(
        "/api/v1/models/vehicle-detector/9.9.9/license-evidence/document",
        b"%PDF-1.7\nfixture\n",
        "application/pdf",
    ))
    assert missing.status_code == 404



def test_license_submission_rejects_tampered_uploaded_document(model_api, tmp_path: Path) -> None:
    app, _, models_root, private_key = model_api
    imported = _request(app, _model_zip(tmp_path / "tamper-evidence-model.zip", private_key))
    assert imported.status_code == 201
    uploaded = _upload_license_evidence(
        app,
        "vehicle-detector",
        "1.0.0",
        b"%PDF-1.7\nOriginal evidence\n%%EOF\n",
    )
    filename = uploaded["evidence_reference"].rsplit("/", 1)[-1]
    (models_root / "license_evidence" / filename).write_bytes(b"%PDF-1.7\nTampered evidence\n%%EOF\n")
    response = _json_request(
        app,
        "/api/v1/models/vehicle-detector/1.0.0/license-evidence",
        {
            "license_id": "unreviewed-test-license",
            "license_name": "Test License",
            "license_url": "https://licenses.example.test/model",
            "rights_summary": "Allows commercial use and redistribution of this test model package.",
            "commercial_use_allowed": True,
            "redistribution_allowed": True,
            "attribution_required": False,
            "evidence_reference": uploaded["evidence_reference"],
            "evidence_sha256": uploaded["evidence_sha256"],
            "submitted_by": "submitter-03",
        },
    )
    assert response.status_code == 409
    assert "does not match" in response.json()["detail"]
