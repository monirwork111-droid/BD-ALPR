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
from bdalpr.hub.publisher_cli import (
    inspect_publisher_public_key,
    sign_model_package,
    trust_publisher_key,
    trust_publisher_public_key,
)
from bdalpr.hub.publisher_trust import (
    PublisherSignatureError,
    VerifiedPublisher,
    verify_publisher_signature,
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
    "PublisherSignatureError",
    "RegisteredModelVersion",
    "VerifiedPublisher",
    "ValidationIssue",
    "VerifiedModelPackage",
    "assign_group_splits",
    "inspect_publisher_public_key",
    "load_model_manifest",
    "safe_extract_archive",
    "sign_model_package",
    "trust_publisher_key",
    "trust_publisher_public_key",
    "verify_publisher_signature",
    "validate_archive_entries",
    "validate_model_compatibility",
    "verify_model_package",
]
