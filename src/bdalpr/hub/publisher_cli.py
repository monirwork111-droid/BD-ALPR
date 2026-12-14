"""Offline CLI helpers for signing model packages and trusting publisher public keys."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import tempfile
from pathlib import Path

from bdalpr.hub.model_package import verify_model_package
from bdalpr.hub.publisher_trust import SIGNATURE_FILENAME, signature_message


def trust_publisher_key(
    publisher_id: str,
    public_key_path: str | Path,
    trusted_publishers_dir: str | Path,
) -> str:
    """Add an explicitly reviewed PEM Ed25519 public key to the local trust store."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    if not publisher_id or len(publisher_id) > 128 or not publisher_id[0].isalnum() or any(
        not (character.isascii() and (character.isalnum() or character in "._-"))
        for character in publisher_id
    ):
        raise ValueError("Publisher ID must be 1-128 safe ASCII letters, digits, dot, underscore or hyphen.")
    key_path = Path(public_key_path)
    if key_path.is_symlink() or not key_path.is_file() or key_path.stat().st_size > 16 * 1024:
        raise ValueError("Public key must be a regular PEM file no larger than 16 KiB.")
    try:
        loaded = serialization.load_pem_public_key(key_path.read_bytes())
    except (OSError, ValueError) as exc:
        raise ValueError("Public key file is not a valid PEM key.") from exc
    if not isinstance(loaded, Ed25519PublicKey):
        raise ValueError("Only Ed25519 public keys are accepted.")
    public_bytes = loaded.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key_id = hashlib.sha256(public_bytes).hexdigest()
    trust_root = Path(trusted_publishers_dir)
    if trust_root.is_symlink():
        raise ValueError("Trusted publisher directory must not be a symlink.")
    trust_root.mkdir(parents=True, exist_ok=True)
    destination = trust_root / f"{key_id}.json"
    record = {
        "algorithm": "Ed25519",
        "publisher_id": publisher_id,
        "key_id": key_id,
        "public_key": base64.b64encode(public_bytes).decode("ascii"),
    }
    encoded = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    if destination.exists() or destination.is_symlink():
        if destination.is_symlink() or not destination.is_file() or destination.read_bytes() != encoded:
            raise FileExistsError("A different trust record already exists for this public key ID.")
        return key_id
    fd, temporary_name = tempfile.mkstemp(prefix=".publisher-key-", suffix=".tmp", dir=trust_root)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Publisher trust record appeared during provisioning.")
        os.replace(temporary_name, destination)
    except OSError:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise
    return key_id


def sign_model_package(
    package_root: str | Path,
    publisher_id: str,
    private_key_path: str | Path,
    *,
    replace: bool = False,
) -> str:
    """Sign a verified package directory with an offline Ed25519 private key."""
    from getpass import getpass

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    if (
        not publisher_id
        or len(publisher_id) > 128
        or not publisher_id[0].isascii()
        or not publisher_id[0].isalnum()
        or any(not (character.isascii() and (character.isalnum() or character in "._-")) for character in publisher_id)
    ):
        raise ValueError("Publisher ID must be 1-128 safe ASCII letters, digits, dot, underscore or hyphen.")
    root = Path(package_root)
    key_path = Path(private_key_path)
    if key_path.is_symlink() or not key_path.is_file() or key_path.stat().st_size > 64 * 1024:
        raise ValueError("Private key must be a regular PEM file no larger than 64 KiB.")
    try:
        key_path.resolve(strict=True).relative_to(root.resolve(strict=True))
    except ValueError:
        pass
    else:
        raise ValueError("Keep the private signing key outside the model package directory.")
    raw_key = key_path.read_bytes()
    try:
        private_key = serialization.load_pem_private_key(raw_key, password=None)
    except TypeError:
        password = getpass("Private key passphrase: ").encode("utf-8")
        private_key = serialization.load_pem_private_key(raw_key, password=password)
    except (OSError, ValueError) as exc:
        raise ValueError("Private key file is not a valid PEM private key.") from exc
    if not isinstance(private_key, Ed25519PrivateKey):
        raise ValueError("Only Ed25519 private keys are accepted.")

    verified = verify_model_package(root)
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    key_id = hashlib.sha256(public_bytes).hexdigest()
    signature = private_key.sign(signature_message(verified, publisher_id, key_id))
    envelope = {
        "algorithm": "Ed25519",
        "publisher_id": publisher_id,
        "key_id": key_id,
        "signature": base64.b64encode(signature).decode("ascii"),
    }
    destination = root / SIGNATURE_FILENAME
    if destination.is_symlink():
        raise ValueError("Publisher signature destination must not be a symlink.")
    if destination.exists() and not replace:
        raise FileExistsError("Publisher signature already exists; use --replace to replace it.")
    encoded = (json.dumps(envelope, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    fd, temporary_name = tempfile.mkstemp(prefix=".publisher-signature-", suffix=".tmp", dir=root)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, destination)
    except OSError:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise
    return key_id


def _trust_main() -> int:
    parser = argparse.ArgumentParser(description="Trust an Ed25519 model publisher public key.")
    parser.add_argument("--publisher-id", required=True)
    parser.add_argument("--public-key", required=True, help="PEM Ed25519 public key file.")
    parser.add_argument("--trust-dir", required=True, help="Local trusted_publishers directory.")
    args = parser.parse_args()
    try:
        key_id = trust_publisher_key(args.publisher_id, args.public_key, args.trust_dir)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Trusted publisher {args.publisher_id}; key_id={key_id}")
    return 0


def _sign_main() -> int:
    parser = argparse.ArgumentParser(description="Sign a model package directory with Ed25519.")
    parser.add_argument("--publisher-id", required=True)
    parser.add_argument("--package-dir", required=True)
    parser.add_argument("--private-key", required=True, help="Offline PEM Ed25519 private key file.")
    parser.add_argument("--replace", action="store_true", help="Replace an existing signature.")
    args = parser.parse_args()
    try:
        key_id = sign_model_package(
            args.package_dir,
            args.publisher_id,
            args.private_key,
            replace=args.replace,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Signed package as {args.publisher_id}; key_id={key_id}")
    return 0


def trust_main() -> None:
    raise SystemExit(_trust_main())


def sign_main() -> None:
    raise SystemExit(_sign_main())


def inspect_publisher_public_key(public_key_pem: bytes) -> str:
    """Parse a PEM Ed25519 public key and return its SHA-256 key fingerprint."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    if not isinstance(public_key_pem, bytes) or not 1 <= len(public_key_pem) <= 16 * 1024:
        raise ValueError("Public key PEM must be between 1 byte and 16 KiB.")
    try:
        loaded = serialization.load_pem_public_key(public_key_pem)
    except ValueError as exc:
        raise ValueError("Public key file is not a valid PEM key.") from exc
    if not isinstance(loaded, Ed25519PublicKey):
        raise ValueError("Only Ed25519 public keys are accepted.")
    raw_key = loaded.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return hashlib.sha256(raw_key).hexdigest()


def trust_publisher_public_key(
    publisher_id: str,
    public_key_pem: bytes,
    trusted_publishers_dir: str | Path,
    *,
    expected_key_id: str,
) -> str:
    """Trust a PEM public key only when its fingerprint matches explicit confirmation."""
    key_id = inspect_publisher_public_key(public_key_pem)
    if key_id != expected_key_id:
        raise ValueError("Public key fingerprint does not match the confirmed key ID.")
    if (
        not publisher_id
        or len(publisher_id) > 128
        or not publisher_id[0].isascii()
        or not publisher_id[0].isalnum()
        or any(not (character.isascii() and (character.isalnum() or character in "._-")) for character in publisher_id)
    ):
        raise ValueError("Publisher ID must be 1-128 safe ASCII letters, digits, dot, underscore or hyphen.")

    from cryptography.hazmat.primitives import serialization

    loaded = serialization.load_pem_public_key(public_key_pem)
    raw_key = loaded.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    trust_root = Path(trusted_publishers_dir)
    if trust_root.is_symlink():
        raise ValueError("Trusted publisher directory must not be a symlink.")
    trust_root.mkdir(parents=True, exist_ok=True)
    destination = trust_root / f"{key_id}.json"
    record = {
        "algorithm": "Ed25519",
        "publisher_id": publisher_id,
        "key_id": key_id,
        "public_key": base64.b64encode(raw_key).decode("ascii"),
    }
    encoded = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\\n").encode("utf-8")
    if destination.exists() or destination.is_symlink():
        if destination.is_symlink() or not destination.is_file() or destination.read_bytes() != encoded:
            raise FileExistsError("A different trust record already exists for this public key ID.")
        return key_id
    fd, temporary_name = tempfile.mkstemp(prefix=".publisher-key-", suffix=".tmp", dir=trust_root)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Publisher trust record appeared during provisioning.")
        os.replace(temporary_name, destination)
    except OSError:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise
    return key_id
