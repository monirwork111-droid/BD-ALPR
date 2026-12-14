"""Explicitly approved cleanup of verified orphaned asset files."""

from __future__ import annotations

from bdalpr.backend.repositories import normalize_relative_asset_path
from bdalpr.backend.services import BackendService, asset_registry_lock
from bdalpr.storage.asset_store import AssetStore, StoredAsset


class CleanupApprovalRequiredError(ValueError):
    """Raised unless the caller explicitly approves this destructive operation."""


class AssetNotOrphanError(ValueError):
    """Raised when database metadata currently references the requested path."""


class AssetFileNotFoundError(FileNotFoundError):
    """Raised when the requested path is not a safe regular file in the store."""


class AssetHashMismatchError(ValueError):
    """Raised when the current file bytes do not match the approved SHA-256."""


class AssetCleanupError(RuntimeError):
    """Raised when cleanup fails or its completion audit cannot be persisted."""


class AssetCleanupService:
    """Delete only explicitly approved files that remain unregistered and hash-matched."""

    def __init__(self, store: AssetStore, backend: BackendService) -> None:
        self._store = store
        self._backend = backend

    def cleanup_orphan(
        self,
        *,
        relative_path: str,
        expected_sha256: str,
        approved: bool,
        reason: str,
    ) -> StoredAsset:
        """Re-check orphan status and hash, audit approval, then remove the file.

        Asset registration and cleanup share a process-wide lock so metadata-only
        registration cannot race this check/delete sequence inside the local API.
        This is intentionally not a scheduled or automatic deletion operation.
        """
        if approved is not True:
            raise CleanupApprovalRequiredError("Explicit approval is required.")
        if not reason or len(reason.strip()) < 10:
            raise ValueError("A cleanup reason of at least 10 characters is required.")
        safe_path = normalize_relative_asset_path(relative_path)
        if len(expected_sha256) != 64 or any(
            character not in "0123456789abcdef" for character in expected_sha256
        ):
            raise ValueError("expected_sha256 must be 64 lowercase hexadecimal characters.")

        with asset_registry_lock():
            registered = self._backend.list_asset_metadata()
            if any(asset.relative_path == safe_path for asset in registered):
                raise AssetNotOrphanError("The asset path is registered in the database.")

            inventory = self._store.scan()
            candidate = next(
                (item for item in inventory.files if item.relative_path == safe_path),
                None,
            )
            if candidate is None:
                raise AssetFileNotFoundError("No safe regular asset file exists at this path.")
            if candidate.sha256 != expected_sha256:
                raise AssetHashMismatchError("The stored file no longer matches the approved hash.")

            audit_details = {
                "relative_path": candidate.relative_path,
                "sha256": candidate.sha256,
                "size_bytes": candidate.size_bytes,
                "reason": reason.strip(),
            }
            self._backend.append_audit_event(
                actor_id="local-user",
                action="asset.orphan_cleanup_approved",
                target_type="asset_file",
                target_id=candidate.relative_path,
                details=audit_details,
            )

            try:
                removed = self._store.remove_if_matches(
                    candidate.relative_path,
                    expected_sha256,
                )
            except Exception as exc:
                self._backend.append_audit_event(
                    actor_id="local-user",
                    action="asset.orphan_cleanup_failed",
                    target_type="asset_file",
                    target_id=candidate.relative_path,
                    details={**audit_details, "error_type": type(exc).__name__},
                )
                raise AssetCleanupError(
                    "Approved orphan cleanup failed; the file was not confirmed removed."
                ) from exc

            if not removed:
                self._backend.append_audit_event(
                    actor_id="local-user",
                    action="asset.orphan_cleanup_failed",
                    target_type="asset_file",
                    target_id=candidate.relative_path,
                    details={**audit_details, "error_type": "hash_mismatch"},
                )
                raise AssetHashMismatchError(
                    "The stored file changed after reconciliation; no file was removed."
                )

            try:
                self._backend.append_audit_event(
                    actor_id="local-user",
                    action="asset.orphan_cleanup_completed",
                    target_type="asset_file",
                    target_id=candidate.relative_path,
                    details=audit_details,
                )
            except Exception as exc:
                raise AssetCleanupError(
                    "The file was removed, but the completion audit could not be persisted."
                ) from exc

        return candidate
