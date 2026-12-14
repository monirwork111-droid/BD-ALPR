"""Ed25519 publisher trust and detached model-package signature verification."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from bdalpr.hub.model_package import VerifiedModelPackage

SIGNATURE_FILENAME = "publisher-signature.json"
_SIGNATURE_DOMAIN = b"BD-ALPR-MODEL-PACKAGE-SIGNATURE-V1\0"
_PUBLISHER_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_KEY_ID = re.compile(r"^[0-9a-f]{64}$")
_MAX_SIGNATURE_BYTES = 16 * 1024
_MAX_TRUST_RECORD_BYTES = 8 * 1024


class PublisherSignatureError(ValueError):
    """Raised when a package signature is absent, invalid or untrusted."""


@dataclass(frozen=True, slots=True)
class VerifiedPublisher:
    publisher_id: str
    key_id: str
    algorithm: str = "Ed25519"


def signature_message(package: VerifiedModelPackage, publisher_id: str, key_id: str) -> bytes:
    """Return the deterministic, domain-separated bytes signed by a publisher."""
    manifest_path = package.root / "manifest.json"
    try:
        with manifest_path.open("rb") as stream:
            manifest_bytes = stream.read(1024 * 1024 + 1)
        if len(manifest_bytes) > 1024 * 1024:
            raise PublisherSignatureError("Signed model manifest exceeds the 1 MiB limit.")
    except PublisherSignatureError:
        raise
    except OSError as exc:
        raise PublisherSignatureError("Unable to read signed model manifest.") from exc
    payload = {
        "schema": "bdalpr.model-package.signature.v1",
        "publisher_id": publisher_id,
        "key_id": key_id,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "artifacts": dict(sorted(package.file_hashes.items())),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return _SIGNATURE_DOMAIN + canonical


def verify_publisher_signature(
    package: VerifiedModelPackage,
    trusted_publishers_dir: str | Path,
) -> VerifiedPublisher:
    """Verify a detached Ed25519 signature against an explicitly trusted local key."""
    signature_path = package.root / SIGNATURE_FILENAME
    if signature_path.is_symlink() or not signature_path.is_file():
        raise PublisherSignatureError("A trusted publisher signature is required for model import.")
    try:
        with signature_path.open("rb") as stream:
            raw = stream.read(_MAX_SIGNATURE_BYTES + 1)
        if len(raw) > _MAX_SIGNATURE_BYTES:
            raise PublisherSignatureError("Publisher signature metadata exceeds the size limit.")
        envelope = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except PublisherSignatureError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise PublisherSignatureError("Publisher signature metadata is invalid.") from exc
    if not isinstance(envelope, dict) or set(envelope) != {"algorithm", "publisher_id", "key_id", "signature"}:
        raise PublisherSignatureError("Publisher signature metadata has an unexpected schema.")
    publisher_id = envelope.get("publisher_id")
    key_id = envelope.get("key_id")
    if envelope.get("algorithm") != "Ed25519":
        raise PublisherSignatureError("Only Ed25519 model-package signatures are supported.")
    if not isinstance(publisher_id, str) or not _PUBLISHER_ID.fullmatch(publisher_id):
        raise PublisherSignatureError("Publisher ID is invalid.")
    if not isinstance(key_id, str) or not _KEY_ID.fullmatch(key_id):
        raise PublisherSignatureError("Publisher key ID is invalid.")
    signature_text = envelope.get("signature")
    if not isinstance(signature_text, str):
        raise PublisherSignatureError("Publisher signature value must be base64 text.")
    try:
        signature = base64.b64decode(signature_text, validate=True)
    except (ValueError, TypeError) as exc:
        raise PublisherSignatureError("Publisher signature is not valid base64.") from exc
    if len(signature) != 64:
        raise PublisherSignatureError("Ed25519 signatures must contain exactly 64 bytes.")

    trust_root = Path(trusted_publishers_dir)
    if trust_root.is_symlink():
        raise PublisherSignatureError("Trusted publisher directory must not be a symlink.")
    key_path = trust_root / f"{key_id}.json"
    if key_path.is_symlink() or not key_path.is_file():
        raise PublisherSignatureError("Publisher signing key is not trusted on this installation.")
    try:
        with key_path.open("rb") as stream:
            key_record_bytes = stream.read(_MAX_TRUST_RECORD_BYTES + 1)
        if len(key_record_bytes) > _MAX_TRUST_RECORD_BYTES:
            raise PublisherSignatureError("Trusted publisher key record exceeds the size limit.")
        key_record = json.loads(key_record_bytes.decode("utf-8"), object_pairs_hook=_unique_object)
    except PublisherSignatureError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise PublisherSignatureError("Trusted publisher key record is invalid.") from exc
    if not isinstance(key_record, dict) or set(key_record) != {"algorithm", "publisher_id", "key_id", "public_key"}:
        raise PublisherSignatureError("Trusted publisher key record has an unexpected schema.")
    if (
        key_record.get("algorithm") != "Ed25519"
        or key_record.get("publisher_id") != publisher_id
        or key_record.get("key_id") != key_id
    ):
        raise PublisherSignatureError("Publisher identity does not match the trusted key record.")
    encoded_key = key_record.get("public_key")
    if not isinstance(encoded_key, str):
        raise PublisherSignatureError("Trusted public key must be base64 text.")
    try:
        public_key_bytes = base64.b64decode(encoded_key, validate=True)
    except (ValueError, TypeError) as exc:
        raise PublisherSignatureError("Trusted public key is not valid base64.") from exc
    if len(public_key_bytes) != 32 or hashlib.sha256(public_key_bytes).hexdigest() != key_id:
        raise PublisherSignatureError("Trusted public key bytes do not match their key ID.")

    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
        public_key.verify(signature, signature_message(package, publisher_id, key_id))
    except ImportError as exc:
        raise PublisherSignatureError("The cryptography security extra is required for signature verification.") from exc
    except (InvalidSignature, ValueError) as exc:
        raise PublisherSignatureError("Model package publisher signature verification failed.") from exc

    return VerifiedPublisher(publisher_id=publisher_id, key_id=key_id)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON object key: {key}")
        result[key] = value
    return result
