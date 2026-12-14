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

The verifier also rejects undeclared files and any symlink/non-regular entry anywhere in the package tree. Only manifest.json, declared weights and optional declared training state are permitted. The verifier does not execute package code, load ONNX Runtime, prove the legal validity of a license identifier, authenticate the publisher, or verify a digital signature. A matching SHA-256 proves byte consistency against the manifest only; it does not prove who created the manifest. Signature verification and trusted publisher policy remain future work.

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

The API reports publisher_authenticated=false and license_approved=false. A license_id string is metadata only; it is not legal approval. Trusted publisher signatures, license-evidence review, compatibility evaluation, model execution/health checks, dataset import/export, package export, aggregate quotas and cross-resource crash recovery remain future work. Windows runner-backed tests and installer rebuild are pending; source commits alone are not test evidence.
