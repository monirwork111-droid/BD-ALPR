"""Validation contracts for portable dataset and model package manifests.

This module validates metadata and archive member paths. It deliberately does not
extract archives, execute package code, or claim that file hashes were verified.
"""

from __future__ import annotations

import random
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from math import floor, isfinite
from pathlib import PurePosixPath, PureWindowsPath


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_SPLITS = frozenset({"train", "validation", "test"})


class PackageFormat(StrEnum):
    ONNX = "onnx"
    SAFETENSORS = "safetensors"
    PYTORCH_STATE_DICT = "pytorch_state_dict"


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    code: str
    field: str
    message: str


@dataclass(frozen=True, slots=True)
class DatasetItem:
    media_path: str
    sha256: str
    split: str
    group_id: str
    media_type: str
    annotation_path: str | None = None


@dataclass(frozen=True, slots=True)
class DatasetManifest:
    dataset_id: str
    version: str
    license_id: str
    items: tuple[DatasetItem, ...]
    label_map: Mapping[str, int]
    schema_version: str = "1.0"

    def validate(self) -> tuple[ValidationIssue, ...]:
        issues: list[ValidationIssue] = []
        if not self.dataset_id.strip():
            issues.append(ValidationIssue("required", "dataset_id", "Dataset ID is required."))
        if not self.version.strip():
            issues.append(ValidationIssue("required", "version", "Dataset version is required."))
        if not self.license_id.strip():
            issues.append(ValidationIssue("license_required", "license_id", "A license is required."))
        if self.schema_version != "1.0":
            issues.append(
                ValidationIssue("unsupported_schema", "schema_version", "Only schema 1.0 is supported.")
            )
        if not self.items:
            issues.append(
                ValidationIssue(
                    "empty_dataset",
                    "items",
                    "Dataset must contain at least one item.",
                )
            )
        if not self.label_map:
            issues.append(
                ValidationIssue("empty_label_map", "label_map", "Dataset label map is required.")
            )

        paths: set[str] = set()
        group_splits: dict[str, str] = {}
        for index, item in enumerate(self.items):
            field = f"items[{index}]"
            if not _safe_relative_path(item.media_path):
                issues.append(ValidationIssue("unsafe_path", f"{field}.media_path", "Media path must be safe and relative."))
            if item.media_path in paths:
                issues.append(ValidationIssue("duplicate_path", f"{field}.media_path", "Media path is duplicated."))
            paths.add(item.media_path)
            if not _SHA256.fullmatch(item.sha256):
                issues.append(ValidationIssue("invalid_sha256", f"{field}.sha256", "Expected a lowercase SHA-256 hex digest."))
            if item.split not in _SPLITS:
                issues.append(ValidationIssue("invalid_split", f"{field}.split", "Split must be train, validation or test."))
            if not item.group_id.strip():
                issues.append(ValidationIssue("group_required", f"{field}.group_id", "Leakage-control group ID is required."))
            elif item.split in _SPLITS:
                previous = group_splits.setdefault(item.group_id, item.split)
                if previous != item.split:
                    issues.append(
                        ValidationIssue(
                            "split_leakage",
                            f"{field}.group_id",
                            f"Group {item.group_id!r} appears in both {previous} and {item.split}.",
                        )
                    )
            if not item.media_type.strip():
                issues.append(ValidationIssue("required", f"{field}.media_type", "Media type is required."))
            if item.annotation_path is not None and not _safe_relative_path(item.annotation_path):
                issues.append(ValidationIssue("unsafe_path", f"{field}.annotation_path", "Annotation path must be safe and relative."))

        label_ids: set[int] = set()
        for label, label_id in self.label_map.items():
            if not label.strip():
                issues.append(ValidationIssue("invalid_label", "label_map", "Label names must not be empty."))
            if isinstance(label_id, bool) or not isinstance(label_id, int) or label_id < 0:
                issues.append(ValidationIssue("invalid_label_id", f"label_map.{label}", "Label IDs must be non-negative integers."))
            elif label_id in label_ids:
                issues.append(ValidationIssue("duplicate_label_id", f"label_map.{label}", "Label IDs must be unique."))
            else:
                label_ids.add(label_id)
        return tuple(issues)


@dataclass(frozen=True, slots=True)
class ModelPackageManifest:
    package_id: str
    version: str
    format: PackageFormat
    architecture: str
    runtime: str
    weights_path: str
    weights_sha256: str
    license_id: str
    input_schema: Mapping[str, object]
    output_schema: Mapping[str, object]
    preprocessing: Mapping[str, object]
    training_state_path: str | None = None
    training_state_sha256: str | None = None
    schema_version: str = "1.0"

    def validate(self) -> tuple[ValidationIssue, ...]:
        issues: list[ValidationIssue] = []
        required = {
            "package_id": self.package_id,
            "version": self.version,
            "architecture": self.architecture,
            "runtime": self.runtime,
            "license_id": self.license_id,
        }
        for field, value in required.items():
            if not value.strip():
                issues.append(ValidationIssue("required", field, f"{field} is required."))
        if self.schema_version != "1.0":
            issues.append(
                ValidationIssue(
                    "unsupported_schema",
                    "schema_version",
                    "Only schema 1.0 is supported.",
                )
            )
        if not isinstance(self.format, PackageFormat):
            issues.append(
                ValidationIssue("unsupported_format", "format", "Model package format is unsupported.")
            )
        if not _safe_relative_path(self.weights_path):
            issues.append(ValidationIssue("unsafe_path", "weights_path", "Weights path must be safe and relative."))
        if not _SHA256.fullmatch(self.weights_sha256):
            issues.append(ValidationIssue("invalid_sha256", "weights_sha256", "Expected a lowercase SHA-256 hex digest."))
        if not self.input_schema:
            issues.append(ValidationIssue("required", "input_schema", "Model input schema is required."))
        if not self.output_schema:
            issues.append(ValidationIssue("required", "output_schema", "Model output schema is required."))
        if not self.preprocessing:
            issues.append(ValidationIssue("required", "preprocessing", "Preprocessing contract is required."))
        if (self.training_state_path is None) != (self.training_state_sha256 is None):
            issues.append(
                ValidationIssue(
                    "incomplete_training_state",
                    "training_state_path",
                    "Training state path and hash must be supplied together.",
                )
            )
        if self.training_state_path is not None:
            if not _safe_relative_path(self.training_state_path):
                issues.append(ValidationIssue("unsafe_path", "training_state_path", "Training state path must be safe and relative."))
            if self.training_state_sha256 is None or not _SHA256.fullmatch(self.training_state_sha256):
                issues.append(ValidationIssue("invalid_sha256", "training_state_sha256", "Training state hash must be a lowercase SHA-256 digest."))
        return tuple(issues)


@dataclass(frozen=True, slots=True)
class ArchiveEntry:
    path: str
    is_symlink: bool = False


def validate_model_compatibility(
    manifest: ModelPackageManifest,
    *,
    supported_runtimes: Sequence[str],
    supported_architectures: Sequence[str],
) -> tuple[ValidationIssue, ...]:
    issues = list(manifest.validate())
    if manifest.runtime not in supported_runtimes:
        issues.append(
            ValidationIssue("unsupported_runtime", "runtime", f"Runtime {manifest.runtime!r} is not supported.")
        )
    if manifest.architecture not in supported_architectures:
        issues.append(
            ValidationIssue(
                "unsupported_architecture",
                "architecture",
                f"Architecture {manifest.architecture!r} is not supported.",
            )
        )
    return tuple(issues)


def validate_archive_entries(entries: Sequence[ArchiveEntry]) -> tuple[ValidationIssue, ...]:
    issues: list[ValidationIssue] = []
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        field = f"archive[{index}].path"
        if not _safe_relative_path(entry.path):
            issues.append(ValidationIssue("unsafe_path", field, "Archive member path must be safe and relative."))
        normalized = str(PurePosixPath(entry.path))
        if normalized in seen:
            issues.append(ValidationIssue("duplicate_path", field, "Archive member path is duplicated."))
        seen.add(normalized)
        if entry.is_symlink:
            issues.append(ValidationIssue("symlink_forbidden", field, "Symbolic links are not allowed in packages."))
    return tuple(issues)


def _safe_relative_path(value: str) -> bool:
    if not value or "\\" in value or "\x00" in value:
        return False
    posix = PurePosixPath(value)
    windows = PureWindowsPath(value)
    if posix.is_absolute() or windows.is_absolute() or windows.drive or not posix.parts:
        return False
    if str(posix) == ".":
        return False
    reserved_names = {"CON", "PRN", "AUX", "NUL"}
    reserved_names.update(f"COM{index}" for index in range(1, 10))
    reserved_names.update(f"LPT{index}" for index in range(1, 10))
    for part in posix.parts:
        if part.endswith((" ", ".")) or part.split(".", 1)[0].upper() in reserved_names:
            return False
    return all(part not in {"", ".", ".."} for part in posix.parts)


def assign_group_splits(
    group_ids: Sequence[str],
    *,
    ratios: Mapping[str, float] | None = None,
    seed: int = 42,
) -> dict[str, str]:
    """Create deterministic group-level splits without leaking a group across sets.

    Ratios are proportions and must sum to 1.0. Every non-zero split receives at
    least one group when enough distinct groups are available.
    """
    split_order = ("train", "validation", "test")
    requested = (
        {"train": 0.8, "validation": 0.1, "test": 0.1}
        if ratios is None
        else ratios
    )
    if set(requested) - set(split_order):
        raise ValueError("Only train, validation and test split names are supported.")
    weights = {name: float(requested.get(name, 0.0)) for name in split_order}
    if any(not isfinite(weight) or weight < 0 for weight in weights.values()):
        raise ValueError("Split ratios must be finite and non-negative.")
    if not isfinite(sum(weights.values())) or abs(sum(weights.values()) - 1.0) > 1e-9:
        raise ValueError("Split ratios must sum to 1.0.")

    supplied_groups = tuple(group_ids)
    if any(not group_id.strip() for group_id in supplied_groups):
        raise ValueError("Group IDs must not be empty.")
    groups = sorted(set(supplied_groups))
    if not groups:
        raise ValueError("At least one non-empty group ID is required.")
    active = [name for name in split_order if weights[name] > 0]
    if len(groups) < len(active):
        raise ValueError("There are not enough distinct groups to populate every requested split.")

    exact = {name: len(groups) * weights[name] for name in split_order}
    counts = {name: floor(exact[name]) for name in split_order}
    remainder = len(groups) - sum(counts.values())
    remainder_order = sorted(
        active,
        key=lambda name: (exact[name] - counts[name], -split_order.index(name)),
        reverse=True,
    )
    for name in remainder_order[:remainder]:
        counts[name] += 1

    for name in active:
        if counts[name] == 0:
            donor = max(active, key=lambda candidate: counts[candidate])
            if counts[donor] <= 1:
                raise ValueError("Unable to populate all requested splits.")
            counts[donor] -= 1
            counts[name] += 1

    random.Random(seed).shuffle(groups)
    assignment: dict[str, str] = {}
    offset = 0
    for name in split_order:
        for group_id in groups[offset : offset + counts[name]]:
            assignment[group_id] = name
        offset += counts[name]
    return assignment
