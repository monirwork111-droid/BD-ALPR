"""Safe manifest contracts for portable datasets and model packages."""

from bdalpr.hub.archive import (
    ArchiveInspection,
    PackageArchiveError,
    safe_extract_archive,
)
from bdalpr.hub.manifest import (
    ArchiveEntry,
    DatasetItem,
    DatasetManifest,
    ModelPackageManifest,
    PackageFormat,
    ValidationIssue,
    assign_group_splits,
    validate_archive_entries,
    validate_model_compatibility,
)

__all__ = [
    "ArchiveEntry",
    "ArchiveInspection",
    "PackageArchiveError",
    "DatasetItem",
    "DatasetManifest",
    "ModelPackageManifest",
    "PackageFormat",
    "ValidationIssue",
    "assign_group_splits",
    "safe_extract_archive",
    "validate_archive_entries",
    "validate_model_compatibility",
]
