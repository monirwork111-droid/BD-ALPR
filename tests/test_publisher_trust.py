"""Trusted Ed25519 publisher signature tests."""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from bdalpr.hub.model_package import verify_model_package
from bdalpr.hub.publisher_trust import (
    SIGNATURE_FILENAME,
    PublisherSignatureError,
    signature_message,
    verify_publisher_signature,
)


def _signed_package(root: Path, trusted: Path, *, private_key: Ed25519PrivateKey | None = None) -> tuple[Path, str]:
    root.mkdir()
    weights = b"synthetic-model-weights"
    (root / "weights").mkdir()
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
    manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    (root / "manifest.json").write_bytes(manifest_bytes)
    signer = private_key or Ed25519PrivateKey.generate()
    public_key = signer.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key_id = hashlib.sha256(public_key).hexdigest()
    verified = verify_model_package(root)
    signature = signer.sign(signature_message(verified, "test-publisher", key_id))
    (root / SIGNATURE_FILENAME).write_text(
        json.dumps({
            "algorithm": "Ed25519",
            "publisher_id": "test-publisher",
            "key_id": key_id,
            "signature": base64.b64encode(signature).decode("ascii"),
        }),
        encoding="utf-8",
    )
    trusted.mkdir(parents=True, exist_ok=True)
    (trusted / f"{key_id}.json").write_text(
        json.dumps({
            "algorithm": "Ed25519",
            "publisher_id": "test-publisher",
            "key_id": key_id,
            "public_key": base64.b64encode(public_key).decode("ascii"),
        }),
        encoding="utf-8",
    )
    return root, key_id


def test_ed25519_signature_verifies_against_explicitly_trusted_key(tmp_path: Path) -> None:
    package_root, key_id = _signed_package(tmp_path / "package", tmp_path / "trusted")
    verified = verify_model_package(package_root)
    publisher = verify_publisher_signature(verified, tmp_path / "trusted")
    assert publisher.publisher_id == "test-publisher"
    assert publisher.key_id == key_id
    assert publisher.algorithm == "Ed25519"


def test_signature_rejects_manifest_tampering(tmp_path: Path) -> None:
    package_root, _ = _signed_package(tmp_path / "package", tmp_path / "trusted")
    manifest_path = package_root / "manifest.json"
    manifest_path.write_bytes(manifest_path.read_bytes() + b" ")
    verified = verify_model_package(package_root)
    with pytest.raises(PublisherSignatureError, match="signature verification failed"):
        verify_publisher_signature(verified, tmp_path / "trusted")


def test_signature_rejects_unknown_publisher_key(tmp_path: Path) -> None:
    package_root, _ = _signed_package(tmp_path / "package", tmp_path / "trusted")
    verified = verify_model_package(package_root)
    with pytest.raises(PublisherSignatureError, match="not trusted"):
        verify_publisher_signature(verified, tmp_path / "empty-trust-store")


def test_signature_is_required_and_metadata_is_bounded(tmp_path: Path) -> None:
    package_root, _ = _signed_package(tmp_path / "package", tmp_path / "trusted")
    (package_root / SIGNATURE_FILENAME).unlink()
    verified = verify_model_package(package_root)
    with pytest.raises(PublisherSignatureError, match="required"):
        verify_publisher_signature(verified, tmp_path / "trusted")
