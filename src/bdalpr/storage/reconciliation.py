"""Read-only reconciliation between stored files and PostgreSQL asset metadata."""

from __future__ import annotations

from dataclasses import dataclass

from bdalpr.backend.services import AssetMetadataSnapshot, BackendService
from bdalpr.storage.asset_store import AssetStore, StoredAsset


@dataclass(frozen=True)
class AssetHashMismatch:
    """A file exists at a registered path but differs from database metadata."""

    relative_path: str
    database_sha256: str
    stored_sha256: str
    database_size_bytes: int
    stored_size_bytes: int


@dataclass(frozen=True)
class AssetReconciliationReport:
    """Read-only comparison result; no file or database rows are changed."""

    matched_paths: tuple[str, ...]
    orphan_files: tuple[StoredAsset, ...]
    missing_assets: tuple[AssetMetadataSnapshot, ...]
    hash_mismatches: tuple[AssetHashMismatch, ...]
    temporary_paths: tuple[str, ...]
    unsafe_paths: tuple[str, ...]
    scan_errors: tuple[str, ...]

    @property
    def has_issues(self) -> bool:
        return any(
            (
                self.orphan_files,
                self.missing_assets,
                self.hash_mismatches,
                self.temporary_paths,
                self.unsafe_paths,
                self.scan_errors,
            )
        )


class AssetReconciliationService:
    """Compare file hashes and paths with database metadata without auto-deleting."""

    def __init__(self, asset_store: AssetStore, backend_service: BackendService) -> None:
        self._asset_store = asset_store
        self._backend_service = backend_service

    def reconcile(self) -> AssetReconciliationReport:
        inventory = self._asset_store.scan()
        database_assets = self._backend_service.list_asset_metadata()
        database_by_path = {asset.relative_path: asset for asset in database_assets}
        files_by_path = {asset.relative_path: asset for asset in inventory.files}

        matched: list[str] = []
        orphan_files: list[StoredAsset] = []
        missing_assets: list[AssetMetadataSnapshot] = []
        mismatches: list[AssetHashMismatch] = []

        for relative_path, stored in sorted(files_by_path.items()):
            registered = database_by_path.get(relative_path)
            if registered is None:
                orphan_files.append(stored)
            elif (
                registered.sha256 != stored.sha256
                or registered.size_bytes != stored.size_bytes
            ):
                mismatches.append(
                    AssetHashMismatch(
                        relative_path=relative_path,
                        database_sha256=registered.sha256,
                        stored_sha256=stored.sha256,
                        database_size_bytes=registered.size_bytes,
                        stored_size_bytes=stored.size_bytes,
                    )
                )
            else:
                matched.append(relative_path)

        for relative_path, registered in sorted(database_by_path.items()):
            if relative_path not in files_by_path:
                missing_assets.append(registered)

        return AssetReconciliationReport(
            matched_paths=tuple(matched),
            orphan_files=tuple(orphan_files),
            missing_assets=tuple(missing_assets),
            hash_mismatches=tuple(mismatches),
            temporary_paths=inventory.temporary_paths,
            unsafe_paths=inventory.unsafe_paths,
            scan_errors=inventory.errors,
        )
