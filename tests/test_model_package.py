"""Tests for strict on-disk model package verification."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from bdalpr.hub.model_package import (
    ModelPackageError,
    load_model_manifest,
    verify_model_package,
)


def _package(root: Path, *, weights: bytes = b"synthetic-onnx") -> Path:
    (root / "weights").mkdir(parents=True)
    (root / "weights" / "model.onnx").write_bytes(weights)
    manifest = {
        "schema_version": "1.0",
        "package_id": "vehicle-detector",
        "version": "0.1.0",
        "format": "onnx",
        "architecture": "yolox",
        "runtime": "onnxruntime",
        "weights_path": "weights/model.onnx",
        "weights_sha256": hashlib.sha256(weights).hexdigest(),
        "license_id": "project-owned",
        "input_schema": {"width": 640, "height": 640, "layout": "NCHW", "dtype": "float32", "color": "RGB"},
        "output_schema": {"tensor_format": "yolox_decoded", "labels": ["car"]},
        "preprocessing": {"resize": "letterbox", "normalization": "zero_to_one", "letterbox_value": 114},
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def test_verify_model_package_checks_manifest_and_artifact_hash(tmp_path: Path) -> None:
    root = _package(tmp_path / "model")
    result = verify_model_package(root)
    assert result.manifest.package_id == "vehicle-detector"
    assert result.file_hashes == {
        "weights/model.onnx": hashlib.sha256(b"synthetic-onnx").hexdigest()
    }


def test_verify_model_package_rejects_hash_mismatch(tmp_path: Path) -> None:
    root = _package(tmp_path / "model")
    (root / "weights" / "model.onnx").write_bytes(b"tampered")
    with pytest.raises(ModelPackageError, match="SHA-256 mismatch"):
        verify_model_package(root)


def test_verify_model_package_rejects_unsafe_path_and_missing_artifact(tmp_path: Path) -> None:
    root = _package(tmp_path / "model")
    manifest_path = root / "manifest.json"
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload["weights_path"] = "../outside.onnx"
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ModelPackageError, match="unsafe_path"):
        verify_model_package(root)


def test_manifest_rejects_duplicate_json_keys_and_unknown_fields(tmp_path: Path) -> None:
    path = tmp_path / "manifest.json"
    path.write_text('{"package_id":"one","package_id":"two"}', encoding="utf-8")
    with pytest.raises(ModelPackageError, match="valid bounded UTF-8 JSON"):
        load_model_manifest(path)

    root = _package(tmp_path / "model")
    path = root / "manifest.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["unexpected"] = True
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ModelPackageError, match="Unknown model manifest fields"):
        load_model_manifest(path)


def test_verify_model_package_checks_optional_training_state_hash(tmp_path: Path) -> None:
    root = _package(tmp_path / "model")
    state = b"optimizer-state"
    (root / "training").mkdir()
    (root / "training" / "state.bin").write_bytes(state)
    manifest_path = root / "manifest.json"
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload["training_state_path"] = "training/state.bin"
    payload["training_state_sha256"] = hashlib.sha256(state).hexdigest()
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")
    result = verify_model_package(root)
    assert result.file_hashes["training/state.bin"] == hashlib.sha256(state).hexdigest()


def test_verify_model_package_rejects_symlink_artifact(tmp_path: Path) -> None:
    root = _package(tmp_path / "model")
    target = root / "weights" / "model.onnx"
    outside = tmp_path / "outside.onnx"
    outside.write_bytes(target.read_bytes())
    target.unlink()
    try:
        target.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available on this host.")
    with pytest.raises(ModelPackageError, match="Symlinks are forbidden"):
        verify_model_package(root)


def test_verify_model_package_enforces_artifact_size_limit(tmp_path: Path) -> None:
    root = _package(tmp_path / "model")
    with pytest.raises(ModelPackageError, match="size limit"):
        verify_model_package(root, maximum_file_bytes=4)


def test_verify_model_package_rejects_undeclared_files(tmp_path: Path) -> None:
    root = _package(tmp_path / "model")
    (root / "notes.txt").write_text("not covered by the manifest", encoding="utf-8")
    with pytest.raises(ModelPackageError, match="undeclared model package file"):
        verify_model_package(root)


def test_verify_model_package_rejects_unreferenced_symlinks(tmp_path: Path) -> None:
    root = _package(tmp_path / "model")
    outside = tmp_path / "outside.txt"
    outside.write_text("external", encoding="utf-8")
    link = root / "unexpected-link"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available on this host.")
    with pytest.raises(ModelPackageError, match="Symlinks are forbidden"):
        verify_model_package(root)
