"""On-disk model package parsing and integrity verification.

This module validates package metadata and file bytes without importing model code,
opening the model runtime, or claiming that a license has been legally approved.
"""

from __future__ import annotations

import hashlib
import json
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from bdalpr.hub.manifest import ModelPackageManifest, PackageFormat, ValidationIssue


class ModelPackageError(ValueError):
    """Raised when a model package is malformed or fails integrity checks."""


@dataclass(frozen=True, slots=True)
class VerifiedModelPackage:
    root: Path
    manifest: ModelPackageManifest
    file_hashes: dict[str, str]


_MAX_MANIFEST_BYTES = 1024 * 1024
_ALLOWED_FIELDS = frozenset(
    {
        "schema_version",
        "package_id",
        "version",
        "format",
        "architecture",
        "runtime",
        "weights_path",
        "weights_sha256",
        "license_id",
        "input_schema",
        "output_schema",
        "preprocessing",
        "training_state_path",
        "training_state_sha256",
    }
)


def load_model_manifest(path: str | Path) -> ModelPackageManifest:
    """Load a bounded UTF-8 JSON model manifest with duplicate-key rejection."""
    manifest_path = Path(path)
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ModelPackageError("Model manifest must be a regular, non-symlink file.")
    try:
        with manifest_path.open("rb") as stream:
            raw = stream.read(_MAX_MANIFEST_BYTES + 1)
        if len(raw) > _MAX_MANIFEST_BYTES:
            raise ModelPackageError("Model manifest exceeds the 1 MiB limit.")
        payload = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except ModelPackageError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ModelPackageError("Model manifest is not valid bounded UTF-8 JSON.") from exc

    if not isinstance(payload, dict):
        raise ModelPackageError("Model manifest root must be a JSON object.")
    unknown = set(payload) - _ALLOWED_FIELDS
    if unknown:
        raise ModelPackageError(f"Unknown model manifest fields: {', '.join(sorted(unknown))}.")
    required_strings = (
        "package_id",
        "version",
        "architecture",
        "runtime",
        "weights_path",
        "weights_sha256",
        "license_id",
    )
    for field in required_strings:
        if not isinstance(payload.get(field), str):
            raise ModelPackageError(f"Model manifest field {field!r} must be a string.")
    for field in ("input_schema", "output_schema", "preprocessing"):
        if not isinstance(payload.get(field), dict):
            raise ModelPackageError(f"Model manifest field {field!r} must be an object.")
    for field in ("schema_version", "training_state_path", "training_state_sha256"):
        value = payload.get(field)
        if value is not None and not isinstance(value, str):
            raise ModelPackageError(f"Model manifest field {field!r} must be a string.")
    try:
        package_format = PackageFormat(payload.get("format"))
    except (TypeError, ValueError) as exc:
        raise ModelPackageError("Model manifest format is unsupported.") from exc

    return ModelPackageManifest(
        package_id=payload["package_id"],
        version=payload["version"],
        format=package_format,
        architecture=payload["architecture"],
        runtime=payload["runtime"],
        weights_path=payload["weights_path"],
        weights_sha256=payload["weights_sha256"],
        license_id=payload["license_id"],
        input_schema=payload["input_schema"],
        output_schema=payload["output_schema"],
        preprocessing=payload["preprocessing"],
        training_state_path=payload.get("training_state_path"),
        training_state_sha256=payload.get("training_state_sha256"),
        schema_version=payload.get("schema_version", "1.0"),
    )


def verify_model_package(
    package_root: str | Path,
    *,
    maximum_file_bytes: int = 4 * 1024**3,
) -> VerifiedModelPackage:
    """Validate a model manifest and verify all declared artifact hashes.

    Symlinks are rejected for the package root and every path component. Files
    are streamed in bounded chunks; no ONNX graph is executed or loaded here.
    """
    root = Path(package_root)
    if root.is_symlink() or not root.is_dir():
        raise ModelPackageError("Model package root must be a directory, not a symlink.")
    if (
        isinstance(maximum_file_bytes, bool)
        or not isinstance(maximum_file_bytes, int)
        or maximum_file_bytes < 1
    ):
        raise ValueError("maximum_file_bytes must be a positive integer.")

    manifest = load_model_manifest(root / "manifest.json")
    issues = manifest.validate()
    if issues:
        first: ValidationIssue = issues[0]
        raise ModelPackageError(f"{first.code}: {first.field}: {first.message}")

    declared = {manifest.weights_path: manifest.weights_sha256}
    if manifest.training_state_path is not None:
        declared[manifest.training_state_path] = manifest.training_state_sha256 or ""

    allowed_files = {"manifest.json", *declared}
    signature_path = root / "publisher-signature.json"
    if signature_path.is_symlink():
        raise ModelPackageError("Publisher signature metadata must not be a symlink.")
    if signature_path.exists():
        if not signature_path.is_file() or signature_path.stat().st_size > 16 * 1024:
            raise ModelPackageError("Publisher signature metadata must be a regular file no larger than 16 KiB.")
        allowed_files.add("publisher-signature.json")
    for entry in root.rglob("*"):
        try:
            mode = entry.stat(follow_symlinks=False).st_mode
        except OSError as exc:
            raise ModelPackageError("Unable to inspect model package contents safely.") from exc
        if stat.S_ISLNK(mode):
            raise ModelPackageError(f"Symlinks are forbidden in model packages: {entry.relative_to(root)}")
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode):
            raise ModelPackageError(f"Model package contains a non-regular file: {entry.relative_to(root)}")
        relative_entry = entry.relative_to(root).as_posix()
        if relative_entry not in allowed_files:
            raise ModelPackageError(f"Unexpected undeclared model package file: {relative_entry}")

    hashes: dict[str, str] = {}
    for relative, expected_hash in declared.items():
        file_path = _resolve_regular_package_file(root, relative)
        try:
            file_size = file_path.stat().st_size
            if file_size > maximum_file_bytes:
                raise ModelPackageError(f"Model package file exceeds the configured size limit: {relative}")
            digest = hashlib.sha256()
            read_size = 0
            with file_path.open("rb") as stream:
                while chunk := stream.read(1024 * 1024):
                    read_size += len(chunk)
                    if read_size > maximum_file_bytes:
                        raise ModelPackageError(f"Model package file grew beyond the size limit: {relative}")
                    digest.update(chunk)
        except OSError as exc:
            raise ModelPackageError(f"Unable to read model package file: {relative}") from exc
        actual_hash = digest.hexdigest()
        if actual_hash != expected_hash:
            raise ModelPackageError(f"SHA-256 mismatch for model package file: {relative}")
        hashes[relative] = actual_hash

    return VerifiedModelPackage(root=root.resolve(), manifest=manifest, file_hashes=hashes)


def _resolve_regular_package_file(root: Path, relative: str) -> Path:
    posix = PurePosixPath(relative)
    if posix.is_absolute() or not posix.parts or any(part in {"", ".", ".."} for part in posix.parts):
        raise ModelPackageError(f"Unsafe model package path: {relative}")
    candidate = root
    for part in posix.parts:
        candidate = candidate / part
        try:
            if candidate.is_symlink():
                raise ModelPackageError(f"Symlinks are forbidden in model packages: {relative}")
        except OSError as exc:
            raise ModelPackageError(f"Unable to inspect model package path: {relative}") from exc
    try:
        mode = candidate.stat(follow_symlinks=False).st_mode
    except OSError as exc:
        raise ModelPackageError(f"Model package file is missing: {relative}") from exc
    if not stat.S_ISREG(mode):
        raise ModelPackageError(f"Model package artifact must be a regular file: {relative}")
    try:
        candidate.resolve(strict=True).relative_to(root.resolve(strict=True))
    except (OSError, ValueError) as exc:
        raise ModelPackageError(f"Model package path escapes its root: {relative}") from exc
    return candidate


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON object key: {key}")
        result[key] = value
    return result
