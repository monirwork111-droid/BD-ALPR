"""Local immutable model-version registry with atomic activation and rollback.

This registry stores verified package bytes and an activation pointer. When
configured with a trust store, it requires Ed25519 signatures on install, list,
activation and rollback. It does not execute models or approve legal licenses.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path
from threading import RLock

from bdalpr.hub.model_package import (
    ModelPackageError,
    VerifiedModelPackage,
    verify_model_package,
)
from bdalpr.hub.publisher_trust import PublisherSignatureError, verify_publisher_signature


class ModelRegistryError(ValueError):
    """Raised when a model registry operation is invalid or unsafe."""


@dataclass(frozen=True, slots=True)
class RegisteredModelVersion:
    package_id: str
    version: str
    package_path: Path
    file_hashes: dict[str, str]
    license_id: str


@dataclass(frozen=True, slots=True)
class ModelActivation:
    package_id: str
    active_version: str | None
    history: tuple[str, ...]


_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_LOCK = RLock()


class ModelRegistry:
    """Manage immutable package versions and a rollback-capable active pointer."""

    def __init__(
        self,
        root: str | Path,
        *,
        trusted_publishers_dir: str | Path | None = None,
        require_signatures: bool = False,
    ) -> None:
        if type(require_signatures) is not bool:
            raise ValueError("require_signatures must be a boolean.")
        if require_signatures and trusted_publishers_dir is None:
            raise ValueError("A trusted publisher directory is required when signatures are mandatory.")
        self.trusted_publishers_dir = Path(trusted_publishers_dir) if trusted_publishers_dir is not None else None
        self.require_signatures = require_signatures
        self.root = Path(root)
        if self.root.is_symlink():
            raise ModelRegistryError("Registry root cannot be a symlink.")
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.root.is_dir():
            raise ModelRegistryError("Registry root must be a directory.")
        self.packages = self.root / "packages"
        self.active = self.root / "active"
        for directory in (self.packages, self.active):
            if directory.is_symlink():
                raise ModelRegistryError("Registry directories cannot be symlinks.")
            directory.mkdir(exist_ok=True)
            if not directory.is_dir():
                raise ModelRegistryError("Registry paths must be directories.")

    def install(self, source: str | Path) -> RegisteredModelVersion:
        """Verify and copy a package as an immutable version."""
        try:
            verified = verify_model_package(source)
        except ModelPackageError as exc:
            raise ModelRegistryError(f"Model package verification failed: {exc}") from exc
        self._verify_signature(verified)
        package_id = _identifier(verified.manifest.package_id, "package_id")
        version = _identifier(verified.manifest.version, "version")
        package_dir = self.packages / package_id
        with _LOCK:
            _ensure_directory(package_dir)
            destination = package_dir / version
            if destination.exists() or destination.is_symlink():
                raise ModelRegistryError("This model package version is already registered.")
            temporary = Path(tempfile.mkdtemp(prefix=".install-", dir=package_dir))
            staged = temporary / "package"
            try:
                shutil.copytree(verified.root, staged, symlinks=True)
                _reject_unsafe_tree(staged)
                copied = verify_model_package(staged)
                self._verify_signature(copied)
                if (
                    copied.manifest.package_id != package_id
                    or copied.manifest.version != version
                    or copied.file_hashes != verified.file_hashes
                ):
                    raise ModelRegistryError("Copied model package identity or hashes differ from the source.")
                os.replace(staged, destination)
            except (OSError, ModelPackageError, PublisherSignatureError) as exc:
                raise ModelRegistryError(f"Model package installation failed: {exc}") from exc
            finally:
                shutil.rmtree(temporary, ignore_errors=True)
            return RegisteredModelVersion(
                package_id=package_id,
                version=version,
                package_path=destination,
                file_hashes=dict(verified.file_hashes),
                license_id=verified.manifest.license_id,
            )

    def list_versions(self, package_id: str) -> tuple[RegisteredModelVersion, ...]:
        package_id = _identifier(package_id, "package_id")
        package_dir = self.packages / package_id
        if not package_dir.exists():
            return ()
        _ensure_directory(package_dir)
        versions: list[RegisteredModelVersion] = []
        for entry in sorted(package_dir.iterdir()):
            if entry.name.startswith(".install-"):
                continue
            if entry.is_symlink() or not entry.is_dir():
                raise ModelRegistryError("Unexpected non-directory entry in model registry.")
            verified = verify_model_package(entry)
            self._verify_signature(verified)
            if verified.manifest.package_id != package_id or verified.manifest.version != entry.name:
                raise ModelRegistryError("Registered package identity does not match its directory.")
            versions.append(
                RegisteredModelVersion(
                    package_id=package_id,
                    version=entry.name,
                    package_path=entry,
                    file_hashes=dict(verified.file_hashes),
                    license_id=verified.manifest.license_id,
                )
            )
        return tuple(versions)

    def get_activation(self, package_id: str) -> ModelActivation:
        package_id = _identifier(package_id, "package_id")
        state = self._read_state(package_id)
        return ModelActivation(
            package_id=package_id,
            active_version=state["active_version"],
            history=tuple(state["history"]),
        )

    def activate(self, package_id: str, version: str) -> ModelActivation:
        package_id = _identifier(package_id, "package_id")
        version = _identifier(version, "version")
        package_path = self.packages / package_id / version
        with _LOCK:
            verified = verify_model_package(package_path)
            self._verify_signature(verified)
            if verified.manifest.package_id != package_id or verified.manifest.version != version:
                raise ModelRegistryError("Model package identity does not match the requested version.")
            state = self._read_state(package_id)
            previous = state["active_version"]
            history = list(state["history"])
            if previous is not None and previous != version:
                history.append(previous)
            history = list(dict.fromkeys(history))
            history = [item for item in history if item != version]
            self._write_state(package_id, version, history)
        return ModelActivation(package_id, version, tuple(history))

    def rollback(self, package_id: str) -> ModelActivation:
        """Activate the most recently active prior version, preserving history."""
        package_id = _identifier(package_id, "package_id")
        with _LOCK:
            state = self._read_state(package_id)
            if not state["history"]:
                raise ModelRegistryError("No previous model version is available for rollback.")
            target = state["history"][-1]
            verified = verify_model_package(self.packages / package_id / target)
            self._verify_signature(verified)
            if verified.manifest.package_id != package_id or verified.manifest.version != target:
                raise ModelRegistryError("Rollback target identity does not match the registry.")
            current = state["active_version"]
            history = list(state["history"][:-1])
            if current is not None:
                history.append(current)
            self._write_state(package_id, target, history)
        return ModelActivation(package_id, target, tuple(history))

    def _verify_signature(self, verified: VerifiedModelPackage) -> None:
        if not self.require_signatures:
            return
        try:
            verify_publisher_signature(verified, self.trusted_publishers_dir)
        except PublisherSignatureError as exc:
            raise ModelRegistryError(f"Model publisher signature verification failed: {exc}") from exc

    def _read_state(self, package_id: str) -> dict[str, object]:
        path = self.active / f"{package_id}.json"
        if path.is_symlink():
            raise ModelRegistryError("Activation state cannot be a symlink.")
        if not path.exists():
            return {"active_version": None, "history": []}
        try:
            if path.stat().st_size > 64 * 1024:
                raise ModelRegistryError("Activation state exceeds the size limit.")
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ModelRegistryError("Activation state is invalid.") from exc
        if (
            not isinstance(data, dict)
            or set(data) != {"package_id", "active_version", "history"}
            or data["package_id"] != package_id
            or (data["active_version"] is not None and not isinstance(data["active_version"], str))
            or not isinstance(data["history"], list)
            or any(not isinstance(item, str) for item in data["history"])
        ):
            raise ModelRegistryError("Activation state schema is invalid.")
        if data["active_version"] is not None:
            _identifier(data["active_version"], "active_version")
        for item in data["history"]:
            _identifier(item, "history version")
        if len(set(data["history"])) != len(data["history"]):
            raise ModelRegistryError("Activation history contains duplicate versions.")
        return {"active_version": data["active_version"], "history": data["history"]}

    def _write_state(self, package_id: str, active_version: str, history: list[str]) -> None:
        path = self.active / f"{package_id}.json"
        payload = json.dumps(
            {"package_id": package_id, "active_version": active_version, "history": history},
            sort_keys=True,
            separators=(",", ":"),
        )
        fd, temporary_name = tempfile.mkstemp(prefix=f".{package_id}-", suffix=".tmp", dir=self.active)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_name, path)
        except OSError:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise


def _identifier(value: str, field: str) -> str:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value) or value in {".", ".."}:
        raise ModelRegistryError(f"Invalid {field}; use 1-128 safe ASCII letters, digits, dot, underscore or hyphen.")
    return value


def _ensure_directory(path: Path) -> None:
    if path.is_symlink():
        raise ModelRegistryError("Registry directory cannot be a symlink.")
    path.mkdir(parents=True, exist_ok=True)
    if not path.is_dir():
        raise ModelRegistryError("Registry path must be a directory.")


def _reject_unsafe_tree(root: Path) -> None:
    for directory, dirnames, filenames in os.walk(root, followlinks=False):
        base = Path(directory)
        for name in [*dirnames, *filenames]:
            path = base / name
            if path.is_symlink():
                raise ModelRegistryError("Symlinks are forbidden in registered model packages.")
            mode = path.stat(follow_symlinks=False).st_mode
            if name in dirnames:
                if not stat.S_ISDIR(mode):
                    raise ModelRegistryError("Model package contains a non-directory path.")
            elif not stat.S_ISREG(mode):
                raise ModelRegistryError("Model package contains a non-regular file.")
