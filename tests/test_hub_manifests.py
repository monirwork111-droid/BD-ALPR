"""Tests for dataset/model manifest and package path validation."""

from __future__ import annotations

from dataclasses import replace

from bdalpr.hub import (
    ArchiveEntry,
    DatasetItem,
    DatasetManifest,
    ModelPackageManifest,
    PackageFormat,
    assign_group_splits,
    validate_archive_entries,
    validate_model_compatibility,
)


HASH_A = "a" * 64
HASH_B = "b" * 64


def _dataset() -> DatasetManifest:
    return DatasetManifest(
        dataset_id="bd-plates",
        version="1.0.0",
        license_id="CC-BY-4.0",
        items=(
            DatasetItem("images/a.jpg", HASH_A, "train", "vehicle-1", "image/jpeg", "labels/a.json"),
            DatasetItem("images/b.jpg", HASH_B, "validation", "vehicle-2", "image/jpeg", "labels/b.json"),
        ),
        label_map={"plate": 0, "character": 1},
    )


def _model() -> ModelPackageManifest:
    return ModelPackageManifest(
        package_id="plate-detector",
        version="1.0.0",
        format=PackageFormat.ONNX,
        architecture="yolo-family",
        runtime="onnxruntime",
        weights_path="weights/model.onnx",
        weights_sha256=HASH_A,
        license_id="Apache-2.0",
        input_schema={"shape": [1, 3, 640, 640], "dtype": "float32"},
        output_schema={"type": "detections"},
        preprocessing={"color": "RGB", "scale": 0.0039215686},
    )


def test_valid_dataset_manifest_passes() -> None:
    assert _dataset().validate() == ()


def test_dataset_rejects_group_leakage_between_splits() -> None:
    manifest = _dataset()
    leaked = DatasetManifest(
        dataset_id=manifest.dataset_id,
        version=manifest.version,
        license_id=manifest.license_id,
        items=(
            manifest.items[0],
            DatasetItem("images/b.jpg", HASH_B, "test", "vehicle-1", "image/jpeg"),
        ),
        label_map=manifest.label_map,
    )
    assert "split_leakage" in {issue.code for issue in leaked.validate()}


def test_dataset_rejects_unsafe_paths_hashes_and_duplicate_labels() -> None:
    manifest = DatasetManifest(
        dataset_id="bad",
        version="1",
        license_id="license",
        items=(DatasetItem("../secret.jpg", "bad", "train", "v1", "image/jpeg"),),
        label_map={"plate": 1, "vehicle": 1},
    )
    codes = {issue.code for issue in manifest.validate()}
    assert {"unsafe_path", "invalid_sha256", "duplicate_label_id"} <= codes


def test_valid_model_manifest_and_runtime_compatibility() -> None:
    assert _model().validate() == ()
    assert validate_model_compatibility(
        _model(),
        supported_runtimes=("onnxruntime",),
        supported_architectures=("yolo-family",),
    ) == ()


def test_model_rejects_unsupported_runtime_and_incomplete_training_state() -> None:
    model = _model()
    incompatible = replace(
        model,
        runtime="unknown-runtime",
        training_state_path="training/state.bin",
    )
    codes = {issue.code for issue in validate_model_compatibility(
        incompatible,
        supported_runtimes=("onnxruntime",),
        supported_architectures=("yolo-family",),
    )}
    assert {"unsupported_runtime", "incomplete_training_state"} <= codes


def test_archive_member_validation_rejects_traversal_and_symlinks() -> None:
    issues = validate_archive_entries(
        (
            ArchiveEntry("models/model.onnx"),
            ArchiveEntry("../outside.txt"),
            ArchiveEntry("links/escape", is_symlink=True),
        )
    )
    assert {issue.code for issue in issues} == {"unsafe_path", "symlink_forbidden"}



def test_group_split_assignment_is_deterministic_and_leakage_safe() -> None:
    groups = [f"vehicle-{index}" for index in range(10)]
    first = assign_group_splits(groups, seed=123)
    second = assign_group_splits(list(reversed(groups)), seed=123)
    assert first == second
    assert {name: list(first.values()).count(name) for name in ("train", "validation", "test")} == {
        "train": 8,
        "validation": 1,
        "test": 1,
    }


def test_group_split_assignment_rejects_invalid_ratios_or_too_few_groups() -> None:
    import pytest

    with pytest.raises(ValueError):
        assign_group_splits(("one", "two"), ratios={"train": 0.8, "validation": 0.1, "test": 0.1})
    with pytest.raises(ValueError):
        assign_group_splits(("one", "two", "three"), ratios={})
    with pytest.raises(ValueError):
        assign_group_splits(("one", "two", "three"), ratios={"train": 0.5, "validation": -0.2, "test": 0.7})
