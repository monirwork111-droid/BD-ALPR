"""Model and dataset package validation and integrity utilities."""

from bdalpr.hub.archive import ArchiveInspection, PackageArchiveError, safe_extract_archive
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
from bdalpr.hub.model_package import (
    ModelPackageError,
    VerifiedModelPackage,
    load_model_manifest,
    verify_model_package,
)
from bdalpr.hub.model_registry import (
    ModelActivation,
    ModelRegistry,
    ModelRegistryError,
    RegisteredModelVersion,
)

__all__ = [
    "ArchiveEntry",
    "ArchiveInspection",
    "DatasetItem",
    "DatasetManifest",
    "ModelActivation",
    "ModelPackageError",
    "ModelPackageManifest",
    "ModelRegistry",
    "ModelRegistryError",
    "PackageArchiveError",
    "PackageFormat",
    "RegisteredModelVersion",
    "ValidationIssue",
    "VerifiedModelPackage",
    "assign_group_splits",
    "load_model_manifest",
    "safe_extract_archive",
    "validate_archive_entries",
    "validate_model_compatibility",
    "verify_model_package",
]
