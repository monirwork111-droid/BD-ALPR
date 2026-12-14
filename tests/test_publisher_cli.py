"""Offline model publisher signing and trust provisioning tests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bdalpr.hub.model_package import verify_model_package
from bdalpr.hub.publisher_cli import sign_model_package, trust_publisher_key
from bdalpr.hub.publisher_trust import verify_publisher_signature


def _package(root: Path) -> Path:
    (root / "weights").mkdir(parents=True)
    weights = b"model-weights"
    (root / "weights" / "model.onnx").write_bytes(weights)
    manifest = {
        "schema_version": "1.0",
        "package_id": "vehicle-detector",
        "version": "1.0.0",
        "format": "onnx",
        "architecture": "yolox",
        "runtime": "onnxruntime",
        "weights_path": "weights/model.onnx",
        "weights_sha256": hashlib.sha256(weights).hexdigest(),
        "license_id": "review-pending",
        "input_schema": {"width": 640, "height": 640, "layout": "NCHW", "dtype": "float32", "color": "RGB"},
        "output_schema": {"tensor_format": "yolox_decoded", "labels": ["car"]},
        "preprocessing": {"resize": "letterbox", "normalization": "zero_to_one", "letterbox_value": 114},
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def test_sign_and_trust_model_package_with_ed25519(tmp_path: Path) -> None:
    package = _package(tmp_path / "package")
    private_key = Ed25519PrivateKey.generate()
    private_path = tmp_path / "publisher-private.pem"
    public_path = tmp_path / "publisher-public.pem"
    private_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    public_path.write_bytes(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    trusted_dir = tmp_path / "trusted_publishers"

    key_id = trust_publisher_key("project-publisher", public_path, trusted_dir)
    assert len(key_id) == 64
    assert trust_publisher_key("project-publisher", public_path, trusted_dir) == key_id
    assert sign_model_package(package, "project-publisher", private_path) == key_id
    verified = verify_model_package(package)
    publisher = verify_publisher_signature(verified, trusted_dir)
    assert publisher.publisher_id == "project-publisher"
    assert publisher.key_id == key_id


def test_signer_refuses_private_key_inside_package(tmp_path: Path) -> None:
    package = _package(tmp_path / "package")
    private_key = Ed25519PrivateKey.generate()
    private_path = package / "private.pem"
    private_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    with pytest.raises(ValueError, match="outside the model package"):
        sign_model_package(package, "project-publisher", private_path)


def test_signer_does_not_overwrite_signature_without_explicit_flag(tmp_path: Path) -> None:
    package = _package(tmp_path / "package")
    private_key = Ed25519PrivateKey.generate()
    private_path = tmp_path / "private.pem"
    private_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    sign_model_package(package, "project-publisher", private_path)
    with pytest.raises(FileExistsError, match="already exists"):
        sign_model_package(package, "project-publisher", private_path)
