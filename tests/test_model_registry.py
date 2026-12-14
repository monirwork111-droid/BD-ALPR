"""Tests for immutable model version installation, activation and rollback."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from bdalpr.hub.model_package import ModelPackageError\nfrom bdalpr.hub.model_registry import ModelRegistry, ModelRegistryError


def _package(root: Path, version: str, weights: bytes | None = None) -> Path:
    payload = weights if weights is not None else f"model-{version}".encode()
    (root / "weights").mkdir(parents=True)
    (root / "weights" / "model.onnx").write_bytes(payload)
    manifest = {
        "schema_version": "1.0",
        "package_id": "vehicle-detector",
        "version": version,
        "format": "onnx",
        "architecture": "yolox",
        "runtime": "onnxruntime",
        "weights_path": "weights/model.onnx",
        "weights_sha256": hashlib.sha256(payload).hexdigest(),
        "license_id": "project-owned",
        "input_schema": {"width": 640, "height": 640, "layout": "NCHW", "dtype": "float32", "color": "RGB"},
        "output_schema": {"tensor_format": "yolox_decoded", "labels": ["car"]},
        "preprocessing": {"resize": "letterbox", "normalization": "zero_to_one", "letterbox_value": 114},
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def test_registry_installs_immutable_versions_and_lists_them(tmp_path: Path) -> None:
    registry = ModelRegistry(tmp_path / "registry")
    first = registry.install(_package(tmp_path / "source-v1", "1.0.0"))
    second = registry.install(_package(tmp_path / "source-v2", "2.0.0"))
    assert first.package_path.is_dir()
    assert second.package_path.is_dir()
    assert [item.version for item in registry.list_versions("vehicle-detector")] == ["1.0.0", "2.0.0"]
    with pytest.raises(ModelRegistryError, match="already registered"):
        registry.install(_package(tmp_path / "source-copy", "1.0.0", b"different"))


def test_registry_activation_and_rollback_are_persisted(tmp_path: Path) -> None:
    registry_root = tmp_path / "registry"
    registry = ModelRegistry(registry_root)
    registry.install(_package(tmp_path / "v1", "1.0.0"))
    registry.install(_package(tmp_path / "v2", "2.0.0"))

    assert registry.get_activation("vehicle-detector").active_version is None
    first = registry.activate("vehicle-detector", "1.0.0")
    assert first.active_version == "1.0.0"
    second = registry.activate("vehicle-detector", "2.0.0")
    assert second.active_version == "2.0.0"
    assert second.history == ("1.0.0",)

    restarted = ModelRegistry(registry_root)
    assert restarted.get_activation("vehicle-detector").active_version == "2.0.0"
    rolled_back = restarted.rollback("vehicle-detector")
    assert rolled_back.active_version == "1.0.0"
    assert rolled_back.history == ("2.0.0",)
    assert restarted.rollback("vehicle-detector").active_version == "2.0.0"


def test_registry_rejects_tampered_package_before_activation(tmp_path: Path) -> None:
    registry = ModelRegistry(tmp_path / "registry")
    installed = registry.install(_package(tmp_path / "v1", "1.0.0"))
    (installed.package_path / "weights" / "model.onnx").write_bytes(b"tampered")
    with pytest.raises(ModelPackageError, match="SHA-256 mismatch"):
        registry.activate("vehicle-detector", "1.0.0")


def test_registry_rejects_invalid_identifiers_and_missing_rollback(tmp_path: Path) -> None:
    registry = ModelRegistry(tmp_path / "registry")
    with pytest.raises(ModelRegistryError, match="Invalid package_id"):
        registry.list_versions("../escape")
    with pytest.raises(ModelRegistryError, match="No previous model version"):
        registry.rollback("vehicle-detector")


def test_registry_rejects_symlink_in_unlisted_package_content(tmp_path: Path) -> None:
    registry = ModelRegistry(tmp_path / "registry")
    source = _package(tmp_path / "source", "1.0.0")
    external = tmp_path / "external.txt"
    external.write_text("not part of weights", encoding="utf-8")
    try:
        (source / "unexpected-link").symlink_to(external)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available on this host.")
    with pytest.raises(ModelRegistryError, match="Symlinks are forbidden"):
        registry.install(source)


def test_registry_ignores_incomplete_hidden_staging_directories(tmp_path: Path) -> None:
    registry = ModelRegistry(tmp_path / "registry")
    registry.install(_package(tmp_path / "source", "1.0.0"))
    staging = registry.packages / "vehicle-detector" / ".install-interrupted"
    staging.mkdir()
    (staging / "partial.bin").write_bytes(b"incomplete")
    assert [item.version for item in registry.list_versions("vehicle-detector")] == ["1.0.0"]
