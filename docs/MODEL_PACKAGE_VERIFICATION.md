# Model package verification contract

**Status:** on-disk manifest parsing and declared-artifact SHA-256 verification implemented; Windows CI verification pending.

## Package layout

A model package directory contains a UTF-8 JSON `manifest.json` and the declared model weights. An optional training-state file may also be declared.

Example manifest for the Vehicle Detection adapter:

```json
{
  "schema_version": "1.0",
  "package_id": "bd-vehicle-detector",
  "version": "0.1.0",
  "format": "onnx",
  "architecture": "yolox",
  "runtime": "onnxruntime",
  "weights_path": "weights/model.onnx",
  "weights_sha256": "<64 lowercase hexadecimal characters>",
  "license_id": "project-owned",
  "input_schema": {
    "width": 640,
    "height": 640,
    "layout": "NCHW",
    "dtype": "float32",
    "color": "RGB"
  },
  "output_schema": {
    "tensor_format": "yolox_decoded",
    "tensor_coordinate_space": "letterboxed_pixels",
    "coordinate_space": "normalized",
    "labels": ["car", "bus", "truck", "motorcycle"]
  },
  "preprocessing": {
    "normalization": "zero_to_one",
    "resize": "letterbox",
    "letterbox_value": 114
  }
}
```

The SHA-256 value must be computed from the exact model artifact bytes. The example is a schema illustration, not a trained model or a claim that the listed classes are already supported by a real checkpoint.

## Verification API

- `load_model_manifest(path)` reads at most 1 MiB of UTF-8 JSON, rejects duplicate keys and unknown fields, converts the declared format and builds the typed manifest.
- `verify_model_package(root)` validates the typed manifest, rejects unsafe/missing/non-regular/symlink artifact paths, streams declared files through SHA-256, and compares each digest with its manifest value.
- Optional training-state path and digest must be supplied together and are verified exactly like the weights file.
- `maximum_file_bytes` defaults to 4 GiB per declared artifact.
- The returned `VerifiedModelPackage` contains the validated manifest and verified digest map.

The verifier also rejects undeclared files and any symlink/non-regular entry anywhere in the package tree. Only manifest.json, declared weights and optional declared training state are permitted. The low-level hash verifier does not itself authenticate the publisher or verify a digital signature. A matching SHA-256 proves byte consistency against the manifest only; it does not prove who created the manifest. The separate publisher_trust module and production API registry now enforce detached Ed25519 signatures against the local trust store. Neither layer executes package code, loads ONNX Runtime or approves legal license rights.

The ONNX Runtime adapter still performs its own runtime graph-contract validation. The verifier is now used by the authenticated Model Hub ZIP import endpoint and immutable model registry installation. The desktop Model Hub can select a ZIP and upload it on a background worker. Import is not activation: it does not execute the model or register a pipeline handler. Production checkpoints remain blocked on documented inference/redistribution rights and representative licensed Bangladesh training/evaluation data.

## Safety

Treat package input as untrusted. Do not run scripts or executable package hooks. Do not extract an archive directly into an active model directory. Keep model packages outside Program Files and preserve prior versions for rollback. The archive extraction utility remains a separate bounded ZIP extraction step; package manifest verification must be performed on the extracted directory before the model is considered eligible for evaluation.


## Authenticated ZIP import workflow

1. The desktop client streams a selected .zip file to authenticated POST /api/v1/models/import; the request does not load the archive into memory as one byte string.
2. The API checks declared and actual upload size against the configurable max_model_package_bytes (4 GiB default).
3. The archive is extracted into a temporary directory under the managed models root using safe_extract_archive: member paths, Windows reserved names, symlinks, encryption, file count, aggregate uncompressed bytes, per-file bytes and compression ratio are checked. Extraction publishes only after validation.
4. verify_model_package validates the manifest and verifies all declared artifacts. Undeclared files and unreferenced symlinks are rejected.
5. ModelRegistry.install performs a second verification and staged-copy hash/identity check before atomically publishing the immutable package version.
6. Temporary upload and extraction staging are removed after success or failure. Import success/failure is recorded as an append-only audit event.

The API reports publisher_authenticated=true only after successful verification against a locally trusted Ed25519 key, while license_approved=false. A license_id string is metadata only; it is not legal approval. License-evidence review, compatibility evaluation, model execution/health checks, dataset import/export, package export, aggregate quotas and cross-resource crash recovery remain future work. Windows runner-backed tests and installer rebuild are pending; source commits alone are not test evidence.


## Trusted publisher signatures

Model ZIP import now requires a detached Ed25519 signature in the package-root file `publisher-signature.json`. The signature envelope is strict UTF-8 JSON with exactly these fields: `algorithm` (`Ed25519`), `publisher_id`, `key_id` (SHA-256 of the 32-byte raw public key), and base64 `signature`. Duplicate keys, unknown fields, invalid IDs, oversized metadata and unknown keys are rejected.

The signed message is domain-separated and binds the exact manifest bytes, the publisher ID, the key ID, and the sorted map of every declared artifact path to its verified SHA-256 digest. The detached signature itself is not treated as an artifact hash. Package verification permits this one bounded signature file and rejects other undeclared files.

### Provision a trusted publisher key

The publisher public key must be verified out-of-band before trusting it. Do not trust a key merely because it was included in the ZIP. The Model Hub desktop UI provides **Trust publisher key...**: it inspects the PEM key on the authenticated local API, displays the complete SHA-256 fingerprint, and requires explicit user confirmation after the fingerprint has been compared with a value obtained through an independent trusted channel. The API rejects trust requests without a matching expected fingerprint and a positive confirmation. The same operation is available from the CLI. Install the optional security dependency and add the public key to the per-user trust store:

```powershell
python -m pip install -e ".[security]"
bd-alpr-trust-publisher --publisher-id project-publisher --public-key C:\Keys\publisher-public.pem --trust-dir "$env:LOCALAPPDATA\BD-ALPR\models\trusted_publishers"
```

The command accepts PEM Ed25519 public keys only. It writes a key record named `<key_id>.json` in the trust directory. The record binds the publisher ID, key ID and raw public key. Trust is local to the current Windows user. Remove a key record to revoke that key; registry listing, activation and rollback then fail closed for versions signed by it.

### Sign a package offline

After preparing a package directory containing only `manifest.json`, declared weights and optional declared training state:

```powershell
bd-alpr-sign-model-package --publisher-id project-publisher --package-dir C:\Staging\vehicle-detector --private-key D:\OfflineKeys\publisher-private.pem
```

For an encrypted PEM private key, the command prompts for its passphrase. The private key must remain outside the package directory and must never be uploaded or committed. ZIP the signed directory, preserving `publisher-signature.json` at the package root, then import it through Model Hub. Re-signing an existing signature requires the explicit `--replace` flag.

The production API constructs the registry with signature enforcement enabled. The registry re-verifies the trusted publisher signature on install, version listing, activation and rollback. A package without a signature, signed by an unknown key, or altered after signing is rejected.

A valid Ed25519 signature authenticates control of a trusted signing key and binds package bytes; it does not establish copyright ownership, redistribution rights, privacy consent, legal license approval, model accuracy or safety. The API continues to report `license_approved=false`; legal evidence review remains a separate release gate.
