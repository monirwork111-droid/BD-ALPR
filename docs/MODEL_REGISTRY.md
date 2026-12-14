# Model registry, version activation and rollback

**Status:** local filesystem registry implementation and regression tests committed; Windows runner verification pending.

## Registry layout

```text
<registry-root>/
  packages/
    <package_id>/
      <version>/
        manifest.json
        weights/...
  active/
    <package_id>.json
```

Packages are immutable after installation. Replacing a registered version is rejected; publish a new version instead. The activation file stores the currently active version and a rollback history. It is written to a temporary file, flushed, and atomically replaced.

## Python API

```python
from bdalpr.hub import ModelRegistry

registry = ModelRegistry(r"C:\ProgramData\BD-ALPR\models")
installed = registry.install(r"C:\staging\vehicle-detector-1.0.0")
versions = registry.list_versions("vehicle-detector")
active = registry.activate("vehicle-detector", "1.0.0")
previous = registry.rollback("vehicle-detector")
```

- `install(source)`: verifies the source package manifest and declared artifact hashes; copies to a staging directory; rejects symlinks and non-regular entries throughout the copied package; verifies hashes again; then atomically moves the staged package into its immutable version directory.
- `list_versions(package_id)`: enumerates registered versions and re-verifies each package before returning it.
- `activate(package_id, version)`: re-verifies the selected package identity and hashes before updating the active-version pointer.
- `rollback(package_id)`: re-verifies and activates the most recently active prior version. The version being left becomes the next rollback target.
- `get_activation(package_id)`: reads the persisted active version and history.

Identifiers are restricted to 1-128 ASCII letters, digits, dot, underscore and hyphen, beginning with an alphanumeric character. Registry package paths are never accepted from a manifest as absolute paths.

## Safety and limits

- The registry stores package bytes and activation metadata only. It does not execute model code or automatically load an active model into the inference runtime.
- Production API registries require an Ed25519 signature from a public key explicitly provisioned in the local trust store. Signature verification binds the manifest and declared artifact hashes. A direct library-created registry remains signature-optional unless constructed with `require_signatures=True`.
- A non-empty `license_id` is metadata, not legal approval or evidence of redistribution rights.
- This implementation uses a process-local reentrant lock. It is intended for one application process; simultaneous writers from multiple processes are not coordinated yet.
- Activation pointer replacement is atomic on the same filesystem, but a power loss during package installation may leave a hidden staging directory; it will not make an incomplete package active.
- The desktop Model Hub UI and API import/activation audit events are connected. Per-user RBAC, cross-resource audit/registry crash recovery, model runtime hot-swap, model health checks and production pipeline registration are not connected yet.
- The verifier's per-file 4 GiB default applies to declared artifacts. This registry has no aggregate package quota yet; disk-space policy and quotas remain to be added.

Do not treat a model as production-ready solely because it installs or activates. Model license review, dataset provenance, real-world Bangladesh evaluation, runtime compatibility and acceptance thresholds are separate release gates.


## ZIP import integration

The authenticated local API now accepts a streamed ZIP model package at POST /api/v1/models/import. It stages the archive under the managed models directory, reuses bounded safe extraction, verifies the strict package manifest/artifact hashes, rejects unmanifested files, then calls install for a second staged-copy verification. The desktop Model Hub exposes ZIP selection and performs upload on a QThread. Import does not activate the package or load it into inference. The production API configures the registry to require trusted Ed25519 signatures and re-verifies them on install, listing, activation and rollback. Legal license approval remains separate and is not inferred from the signature; compatibility/health approval must still be added before production inference. Import audit writes and filesystem registry installation are not one cross-resource transaction.
