# Roadmap — Windows-first delivery

## Active release target
Windows 10/11 x64 EXE + MSI only. Linux, macOS, Docker/VPS/cloud, web deployment and mobile packaging remain deferred until the Windows-first requirements are met.

## Verified packaging foundation
1. PyInstaller onedir standalone application payload.
2. Inno Setup 6 EXE installer.
3. WiX Toolset v5 MSI installer built from the same application payload.
4. Run 49207416409 verified the payload build and startup smoke, EXE compile/install/launch/uninstall, MSI compile/install/repair/launch/uninstall, checksum generation and artifact upload on Windows Server 2022.
5. Artifact ID 16715442296 is the existing 0.1.0 desktop-shell build; it is not the complete ALPR application.
6. Two-version in-place upgrade checks were added after that successful run, but have not yet passed CI.
7. Latest CI run 49210250062 and release run 49210250144 were retried. All jobs again failed before runner allocation (`runner_id=0`, no runner name, no steps/logs). This does not establish a source-code failure or a successful test.
8. Stage-evidence viewer/repository provenance changes triggered Windows CI run 49261265611 and release run 49261265298. Both attempts 1 and 2 failed within seconds with no job steps or downloadable logs; source tests and installer build result are therefore unknown, not confirmed source failures. The subsequent import-order-only commit and Pillow desktop dependency update have not been verified. Latest code runs 49261957192/49261957184 failed after attempt 1 and retry attempt 2 with no job steps/logs; tests and installer build remain unverified. The first Vehicle Detection model-boundary commits triggered runs 49263398502/49263398582, 49263437090/49263437165 and 49263656597/49263656524. These also failed with `steps=null`; job-log downloads returned BlobNotFound, so neither source tests nor installer results can be determined.
8. Native clean-machine Windows 10 and Windows 11 x64 acceptance remains pending.

## Next full-product milestones
1. Persist complete pipeline reports and per-stage structured evidence transactionally; expose authenticated run history and Live Recognition status.
2. Add validated image decoding, reproducible inference job records and immutable stage artifacts.
3. Implement all 14 independent ALPR modules with separately versioned model/config/dataset, inspectable evidence, confidence/quality, warnings/errors and processing time.
4. Dataset annotation/import, leakage-controlled train/validation/test splits, training queues, checkpoints, evaluation, comparison and model promotion.
5. Human review decisions (Approve, Correct, Reject, Need Review), trusted-label gating, calibrated review policy, controlled retraining, approval and rollback.
6. Universal model/dataset hub: package manifests, license/hash/signature validation, compatibility, version registry, import/export and training-state preservation.
7. Complete dashboard, adaptive CPU/GPU runtime, per-user identity/RBAC, audit, backup, restore, retention and crash recovery.
8. End-to-end accuracy, false auto-accept, performance, reliability and security evaluation on licensed, leakage-controlled data.
9. Native Windows 10/11 install/upgrade/repair/rollback/uninstall acceptance and final EXE/MSI release.

## Installer acceptance criteria
- EXE and MSI install the same application version and exact same PyInstaller payload.
- Fresh supported Windows 10/11 x64 installation succeeds without developer tools.
- Prerequisites are checked before changes; privileged/destructive actions require approval.
- App starts, reports health and stops cleanly.
- Data/configuration/log/model/backup locations and permissions are documented and kept outside Program Files.
- Upgrade, repair, rollback and uninstall are tested without deleting user data.
- Offline install works for legally redistributable bundled components; other prerequisites have clear acquisition instructions.
- All 14 pipeline stages report real outputs or explicit not-yet-implemented/error states; no fake success.
- Human review works; unverified predictions never enter supervised training.
- Windows CI passes and native Windows 10/11 acceptance evidence is recorded.
- Artifacts have SHA-256 checksums; code signing is enabled only with a valid signing identity.

A successful package build alone does not prove a production-ready application. Do not mark acceptance criteria complete without implementation and test evidence.


## Vehicle Detection runtime packaging

The Windows CI and release workflows now install the optional `inference` extra (`numpy` and CPU `onnxruntime`). Latest adapter-triggered CI run 49268515614 and release run 49268515681 failed without job steps or retrievable logs, so actual dependency resolution, test results and installer contents remain unknown. The PyInstaller command explicitly collects ONNX Runtime and NumPy so a future licensed ONNX model can run without a developer Python installation. This only packages the inference runtime; no model checkpoint is bundled, and no trained detection capability is implied. CUDA execution is optional and requires a compatible GPU runtime/driver stack on the target PC; CPU remains the supported fallback. Release artifact size and clean-machine startup must be re-verified after the dependency change.


## Model package verifier CI evidence

The on-disk model package verifier commit `6e1f0e891a93268bce498558cfb1ccf5f27f8931` triggered Windows CI run `49270602003` and Windows release run `49270601999`. Both runs completed with failure metadata, but every job reports `steps=null` and `logs_url=null`. There is no runner-backed test, Ruff, PyInstaller, EXE, or MSI output to inspect. Treat the verifier tests and release build as unknown/unverified; do not infer source failure or success from these results.


## Model registry packaging note

The local model registry is implemented as Python filesystem logic and is included through the existing application package. No additional external dependency was introduced. It has not been verified in a runner-backed Windows CI run. Before release acceptance, test installation/activation/rollback under the Windows service/user account model, ProgramData ACLs, disk-full conditions, interrupted installation cleanup, and concurrent application processes. The current lock is process-local only.


## Model registry Windows CI evidence

The model registry hardening commit `429833bc9e8d0b809a64303d568d5e16f6f1b2fe` triggered CI run `49272521074` and EXE/MSI release run `49272521116`. Both are marked failed, but all jobs have null step metadata and null log URLs. Direct retrieval of the Windows test and installer job logs returned GitHub `BlobNotFound` (404). Treat the registry tests and installer build as unknown/unverified, not as confirmed source failures or successes.


Follow-up fixes to model registry identity re-checks, activation verification timing, interrupted staging-directory listing and Python imports were committed after the above CI attempt. No new runner-backed CI result is available for those final fixes; Windows test and installer acceptance remain pending.


## Model Hub desktop page packaging

The Model & Dataset Hub tab provides registered model-version listing, SHA-256 integrity status, authenticated streaming ZIP import, fingerprint-confirmed Ed25519 publisher-key trust, and confirmed activation/rollback through the authenticated loopback API on background workers. Legal license approval is not inferred, and activation does not hot-swap inference. Windows runner-backed tests and packaged GUI smoke remain pending.


## Model Hub ZIP import and verification

The desktop Model Hub can now stream a selected ZIP package to the authenticated loopback API. The API enforces a configurable upload limit, extracts into temporary managed storage using the existing traversal/symlink/encryption/size/compression-ratio checks, verifies the typed manifest and all declared artifact hashes, rejects undeclared files, then installs through the immutable registry with a second staged-copy verification. Temporary staging is cleaned on success/failure and import outcomes are audited. The UI performs the operation on a background QThread. This feature authenticates the trusted Ed25519 signing key but does not approve the license, execute the package, activate it, or hot-swap inference. Added API/client/Qt/package regression tests; current Windows CI and EXE/MSI rebuild are pending and must be verified from runner logs.


The latest import source CI/release runs 49285587996 and 49285588080 (head aee6fe61fb2684556ad5e7a230e249ec83fa6a03) failed immediately with runner_id=0 and empty job steps; the preceding d52a4e4a2a302d4320c68e1e6764a66bc6af50e8 runs 49285517336/49285517592 show the same. No source tests, PySide6 smoke, PostgreSQL integration, PyInstaller build or EXE/MSI lifecycle steps ran, so the outcomes are unknown. The latest streamed-byte-limit test and documentation changes were committed after these runs and are also unverified.


## Trusted model publisher verification

Windows CI and release dependency sets now install the optional `security` extra containing the Ed25519 implementation. Model ZIP import requires a detached Ed25519 signature and a public key explicitly provisioned under the current user's `%LOCALAPPDATA%\BD-ALPR\models\trusted_publishers` directory. Offline CLI tools sign package directories and provision PEM public keys. The production API re-verifies signatures on registry install, version listing, activation and rollback. Signature verification is not legal license approval; the UI/API continues to show license approval as unverified. Added trust, signing, API and registry tests. Current Windows runner execution, PyInstaller payload, EXE/MSI lifecycle and artifact publication remain pending.


The first publisher-trust workflow attempt on head `ea2d6cd6e470f7fc9465a1a0d3b5e764c65e8489` is Windows CI run 49289468944 and release run 49289469054. Every job failed before runner allocation (`runner_id=0`, empty step lists); job-log downloads returned BlobNotFound. Attempt 2 was manually re-run for both workflows and also failed before runner allocation. Until a runner-backed attempt succeeds, publisher-signature tests, GUI smoke, cryptography bundling and installer lifecycle results remain unknown.


Latest source head for the publisher trust UI/export integration is `1616435eceb6376741593f9011f8c61896d3b2c4`. Windows CI run 49290276373 and release run 49290276422 failed before runner allocation on attempts 1 and 2; attempt 3 also failed before runner allocation; all attempts reported runner_id=0 and empty steps. The current source tests, PyInstaller inclusion of cryptography, desktop smoke and installer lifecycle are therefore not yet verified.


## Model license approval gate (source committed; CI pending)

The Model Hub now records license evidence per exact model package version, supports reviewer approve/reject decisions with an audit event, and blocks activation/rollback unless the exact target version is approved. The declared license ID must match the signed manifest. Desktop controls are wired to the authenticated local API. Regression tests and migration checks are committed but have not yet been runner-verified. Evidence references/hashes are not automatically fetched or checked against document bytes, and caller-supplied reviewer IDs are not authenticated identities; per-user RBAC and qualified legal review are still release blockers.


## License evidence document storage (source committed; CI pending)

The Model Hub desktop can select a PDF, UTF-8 TXT, PNG or JPEG document and upload it through the authenticated local API. The API enforces a 25 MiB streaming cap, performs basic content signature/encoding checks, stores bytes under a SHA-256 content-addressed name, and returns the server-computed digest/reference. The authenticated retrieval route rechecks the digest before serving. License submission verifies the stored bytes against the declared digest. Regression tests are committed but not runner-verified. This is not malware scanning, full document parsing or legal review; per-user reviewer RBAC and retention/revocation remain pending.
