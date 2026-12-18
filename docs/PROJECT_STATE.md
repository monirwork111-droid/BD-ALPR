
## 2026-12-17 — Windows CI diagnostics capture
- Inspected latest main, Windows CI workflow, acceptance probe and packaging script. Release workflow run 49810096235 allocated Windows Server 2022 and passed checkout, 8-case acceptance-policy self-test, Python/.NET setup, Inno Setup setup and dependency installation; its project tests/lint step failed, and build/installer steps were skipped. Job metadata exposes no downloadable logs, so the failure cause is unknown.
- Updated Windows CI to retain pytest JUnit XML, Ruff JSON report and explicit exit-code summary in the always-uploaded diagnostics artifact. Requirement WIN-CI-002 added. This is a diagnostic improvement only; its own CI run is pending.
- No native Windows 10/11 client test or new EXE/MSI artifact was produced. Existing successful 0.1.0 installer evidence remains historical and does not represent the complete ALPR product.
- Latest commit after all run updates, including traceability: `cfc61ae3dcb7c1e5f92ff3d73a4ca85076f01241`.

# Project State

**Project:** BD-ALPR Autonomous Learning AI  
**Active release target:** Windows 10/11 x64 EXE + MSI  
**Current phase:** bounded video sampling, derived-frame persistence, authenticated API orchestration, desktop frame preview, validated stage-visualization viewer and Vehicle Detection ONNX Runtime adapter implemented; licensed production weights/dataset, current-source CI verification and installer acceptance remain open  
**Last reviewed:** 2026-12-14  
**Latest video resource correction:** `sample_video_frames` now closes each decoded Pillow frame immediately after PNG encoding, including encoder failures; regression tests are committed but await Windows runner execution.  
**Latest correction:** Windows acceptance probe now enforces Windows 10/11 x64 only and includes an eight-case policy self-test wired into the release workflow. The workflow invocation was corrected to avoid treating an unset `$LASTEXITCODE` as failure; CI execution is pending.

## Latest source and CI
- The complete product target is documented in `docs/MASTER_PROJECT_BLUEPRINT.md` (merged via PR #5, commit `3f7fd20e2187666be37726d5231c1671fbe945d6`). This is a specification, not evidence that the described features are implemented.
- Latest implementation milestones: Vehicle Detection AI boundary and ONNX Runtime YOLOX-style predictor adapter (manifest/runtime compatibility, safe model-weight path and SHA-256 verification, bounded normalized detections, model/version/runtime provenance, stage overlay evidence and CPU fallback; no trained weights or licensed dataset bundled and no default handler registered), authenticated bounded video sampling API, verified image-content streaming, Live Recognition selected-frame preview, reproducible sampling metadata, cross-video content deduplication, cumulative encoded-PNG output-byte enforcement during sampling (256 MiB default) and single-thread PyAV decode configuration. Decoder thread configuration commit: `b52f4eb9fafa1de720bb30aa12e757cf177c7160`; regression assertion: `6f1445c4e631d04d9eb2fb2b0bba701f4dbc1592`. Sampling implementation commits: `5eefa3e2474f423203c1091c65f5ece67c48eb43`, `b47b5e7c7a0c637d29c8c95a47d1211f802cc573`, `ccaf8b920227c2d98280ac0d7309cf786c0d347a`; regression tests: `46315dc365c88c45183c4059192a9d9fe38bfe60`. Key commits: API `c0529c0b0ced249433761935323b8f2cbc385bc3`; desktop preview `36b898482a59330a85eeb3f3967728b4fe20ed5e`; sampling provenance `fca799ad128b40d437bbb2f2748fb4f0abc960b3`; cross-video provenance merge `0000096bf996f717990d4c4224da82bcb0a169ad`; regression test `377aa213ab401f59b9d0e2e8a69e3dbffd98861c`.
- Release run 49207416409 completed successfully on Windows Server 2022: 147 tests passed, 2 skipped; Ruff passed; PyInstaller payload build and startup smoke passed; Inno Setup EXE compile/install/launch/uninstall passed; WiX Toolset v5 MSI compile/install/repair/launch/uninstall passed; output checks, SHA-256 generation and artifact upload passed. Artifact ID 16715442296 (395,810,534 bytes; expires 2027-01-13).
- The above artifact is the existing 0.1.0 desktop-shell package. It does not contain the complete ALPR product.
- Latest CI runs for stage evidence, desktop viewer and repository asset-provenance changes are Windows CI run 49261265611 and release run 49261265298 (head `ae164d0ab91c663b09e9b3c2add289f5f9862367`). Both failed on attempt 1 and attempt 2 within seconds; every job has `steps=null` and `logs_url=null`. The GitHub job metadata contains no test output, so source-level pass/fail is unknown. The latest source-code workflow pair is Windows CI run 49261957192 and release run 49261957184 (head `fe73910a4e5d339a51500b07e84126beafa95932`). Both attempt 1 and the manually retried attempt 2 failed; every job reports `steps=null` and `logs_url=null`. No test or installer output is available, so the source result remains unknown. Current-source CI verification remains pending. Earlier runs 49253114860/49253114801 and 49234476911/49234476749 also failed without usable test logs. Do not infer a code failure or test success from these runs. The new sampling, persistence, API streaming, desktop preview and provenance tests, plus earlier pipeline/migration/validator/hub and upgrade tests, remain unverified on current source.
- Earlier run 49208320849 executed tests: 159 passed, 2 skipped, 1 failed due to a handler-signature mismatch. The mismatch was fixed in source; later runs have not executed the corrected tests.
- ONNX Runtime adapter source/tests and Windows package integration are committed. The adapter source commit `4917445b643d67e1caaf8ba445a04da8444fe670` triggered Windows CI run 49268515614 and release run 49268515681. Both report failure with `steps=null` and `logs_url=null`; job-log retrieval is unavailable, so the adapter tests and installer contents remain unverified. Earlier source runs for the adapter also failed without runner steps/logs. Do not infer source failure or success from these metadata-only results.
- Latest Vehicle Detection source commit `4f9f2c0ebe9d215c11c7c14b3413d2ea2930982d` triggered Windows CI run 49263656597 and release run 49263656524. Both completed as failure, but all job `steps` are null and downloadable job logs return BlobNotFound; source tests and installer output are unknown. Earlier source attempts 49263437090/49263437165 and 49263650974/49263650996 show the same absence of runner steps/logs. Do not infer a source failure or test success from these metadata-only failures.
- Never infer test success from a queued job or a run that did not allocate a runner.

## Implemented foundation
- Read-only Windows host inventory, CPU/memory/storage reporting, GPU candidate discovery and prerequisite/service/listener inventory.
- PySide6 desktop shell with Overview, Live Recognition, Training, Human Review, Model & Dataset Hub, Diagnostics, Settings and an initial AI Pipeline monitor. Product pages remain placeholders.
- User-scoped paths, validated settings persistence, rotating logs and background diagnostics worker.
- Optional FastAPI loopback API with bearer-protected workflow writes and a 14-module catalogue endpoint.
- PostgreSQL models, Alembic migrations, transaction-scoped repositories and services for assets, processing runs, stage evidence, human review and audit events.
- New migration `0002_pipeline_report_payloads` adds durable per-stage `data_json` and `metrics_json`, and explicit `not_implemented` database states.
- Complete 14-stage report persistence validates canonical module ordering, unique stage indices, terminal statuses, bounded metrics/references and finite JSON payloads (512 KiB per stage). Stage rows, final run status/timestamps and `pipeline.report_persisted` audit event commit in one transaction.
- Authenticated API endpoints now execute the dependency-aware PipelineRunner (`POST /api/v1/runs/{run_id}/execute`), persist complete reports (`POST /api/v1/runs/{run_id}/report`), list run history (`GET /api/v1/runs`) and retrieve full run/stage details (`GET /api/v1/runs/{run_id}`). Structured data, metrics, warnings and errors are returned.
- The execution endpoint currently returns one `not_implemented` vehicle-detection stage and 13 dependency-blocked `skipped` stages with the default registry. It does not decode images or infer plates because trained detection/OCR handlers are not registered.
- Managed asset storage with bounded streaming, SHA-256, path/symlink safety, atomic publication, media signature checks, Pillow still-image verification, PyAV AVI/MP4 container and first-frame decoding, pre-decode stream dimension checks, ingestion/reconciliation and explicit-approval hash-guarded cleanup. A deterministic AVI/MP4 frame sampler returns bounded PNG frame artifacts with frame indices, decoder timestamps when available and SHA-256. `VideoFramePersistenceService` stores derived PNGs as provenance-linked media assets with global content-addressed paths, byte limits, retry-safe reuse and merged provenance for repeated frame content across source videos. Authenticated API routes sample registered videos and stream hash/signature-verified image assets; Live Recognition can request sampling and preview selected stored frames. Current-source CI verification, hard decoder wall-clock/codec-internal memory limits and actual model-produced visual evidence remain pending.
- Windows CI on Windows Server 2022/2025 and PostgreSQL 16 integration.
- Initial 14-stage registry and typed pipeline result contracts, including dependency validation, failure isolation, confidence/quality bounds, timing, structured stage output and explicit `not_implemented` states. Authenticated module-catalogue API and desktop AI Pipeline table use the same registry. Only the rule-based Bangladesh plate-format validator is registered; upstream OCR and detection models are not.
- Added schema-v1 normalized-coordinate stage visualization evidence (canonical UUID image-asset reference + SHA-256, bounding boxes, polygons and keypoints), strict finite/range/bounds validation, and a Pillow overlay renderer. `StageResult` and API schemas reject visual evidence on failed, skipped and `not_implemented` stages. Repository transactions require the referenced UUID to resolve to a registered image asset with the same SHA-256 and require that asset to be the run's source image or carry source-video/source-asset derivation metadata linking it to the run. Live Recognition now selects stage evidence, fetches the registered image through the authenticated content endpoint, verifies its SHA-256 and renders the overlay on a QThread. No AI stage currently produces detections; the viewer is ready for model-produced evidence only.
- Dataset/model manifest validation contracts, deterministic group-level split assignment, and bounded ZIP extraction with path/symlink/size/compression-ratio checks, expected SHA-256 verification and atomic publication. Full dataset manifest parsing/import/export and model compatibility enforcement remain pending; model package signatures are now implemented separately.
- Conservative Bangladesh plate syntax parser based on Road Transport Rules 2022, Rule 36 and Schedules 6/7. Versioned catalogue includes all 72 official registration-area labels, 31 Bengali class symbols, explicit aliases and class-specific series bounds. Series 01–10, western digits, unknown areas/classes and historical/special layouts require review. It does not verify BRTA ownership or registration status.

## Windows acceptance preparation
- Added a read-only PowerShell acceptance probe at `scripts/windows_acceptance_probe.ps1` with optional expected install-root and version checks. It records OS/build, x64 architecture, RAM, free system-drive capacity, uninstall registry entries and payload/version evidence. This is preparation only; it is not a native Windows 10/11 acceptance result.

## Windows packaging
- PyInstaller onedir application payload, Inno Setup EXE installer, WiX Toolset v5 MSI definition, local PowerShell packaging script and release workflow are committed.
- Windows Server 2022 CI has verified the payload build path, EXE install/launch/uninstall, MSI install/repair/launch/uninstall, checksum generation and artifact upload in run 49207416409.
- Two-version upgrade tests were subsequently added but are not yet verified. Clean Windows 10/11 acceptance and code signing remain outstanding. Do not sign binaries without an authorized signing identity.

## Full product requirements still outstanding
- Real independently trainable/evaluated models for all 14 ALPR stages, including model adapters, licensed representative datasets and measured metrics.
- Camera capture and end-to-end model-backed inference. Image/video file upload and persisted pipeline orchestration now exist, but model inference is not implemented and the new desktop integration is awaiting runner-backed CI verification.
- Full 16-page dashboard and real-time operational analytics.
- Dataset annotation/import, leakage-controlled splits, training queues, checkpoints, evaluation and model comparison.
- Human review queue and verified-correction workflow; only trusted labels may enter training.
- Controlled learning, calibrated 95% approval policy, model promotion, history and rollback.
- Universal model/dataset hub with dataset import/export, model export, compatibility, legal license evidence and full lifecycle integration.
- Adaptive compute/runtime verification for CPU/GPU backends.
- Per-user identity/RBAC, stronger secret lifecycle, audit, retention, encrypted backup/restore and recovery.
- Windows 10/11 native clean-machine acceptance, installer upgrade/rollback verification and final release evidence.

## Safety and release rules
- Never claim an installer or feature is complete without successful tests and recorded evidence.
- A missing model handler is `not_implemented`; failed, skipped, review-required or uncertain upstream stages must block downstream execution.
- Never train on unverified predictions or silently alter source media.
- Never delete user data during upgrade/uninstall or perform privileged/destructive actions without approval.
- Keep settings, logs, datasets, models and backups outside Program Files.
- Do not sign binaries without an authorized signing identity.

## Next implementation sequence
1. Restore usable Windows CI runner execution and verify current desktop/API/video sampling tests; investigate the Actions runner/logging failure separately from source correctness.
2. Complete CI verification for the stage-evidence viewer, then implement reproducible inference job records, hard decoder process isolation/time limits and retention; preserve original media.
3. Implement independently versioned model adapters and training/evaluation lifecycle for each module using licensed datasets.
4. Implement human review, trusted-label gating, dataset annotation/import and controlled learning.
5. Complete model/dataset hub, compute scheduler, backup/recovery, dashboard analytics and per-user RBAC.
6. Run complete end-to-end, security, performance and native Windows 10/11 acceptance; update traceability from actual evidence.


## Derived video-frame persistence milestone (CI pending)

- Added `VideoFramePersistenceService` to verify sampled PNG payloads, dimensions and SHA-256 before storing them as immutable media assets.
- Derived assets record source asset ID, frame index and decoder timestamp; content-addressed paths deduplicate identical frame bytes and make retries safe.
- Enforced a total derived-byte budget and hash-guarded compensation if database registration fails. Each frame commits independently; partial batches are resumed by retry rather than represented as one atomic transaction.
- Added tests for persistence, provenance, ordering, duplicate content, hash validation, size limits and cleanup after database failure.
- The authenticated `POST /api/v1/assets/{asset_id}/sample-frames` endpoint now invokes bounded sampling and derived-frame persistence for registered AVI/MP4 assets. API tests cover authentication, sampler configuration and persisted asset metadata using a deterministic sampler stub; actual PyAV decoding is covered separately by video-sampling tests. Stage overlay API/desktop viewer is implemented in the later stage-visualization milestone; decoder wall-clock/memory limits and runner-backed CI verification remain pending.


## Authenticated video frame API milestone (CI pending)

- Added `POST /api/v1/assets/{asset_id}/sample-frames`, protected by the existing bearer-token workflow router.
- The endpoint accepts only registered AVI/MP4 source assets, opens the managed source file read-only, and runs deterministic frame sampling in a worker thread.
- Frame stride, maximum decoded frames and maximum sampled frames are bounded query parameters. The derived PNG frames are persisted through `VideoFramePersistenceService` with the exact sampling parameters and source-video SHA-256; the response includes those settings plus frame index, timestamp, asset ID, relative path, SHA-256, byte size and dimensions.
- Added API tests for authentication, query propagation, reproducible sampling provenance and database-visible derived asset registration using a deterministic sampler stub. These tests do not replace the PyAV decoder tests.
- CI has not allocated runners for recent runs; no test-pass claim is made. Stage overlay viewer is implemented in a later milestone; decoder wall-clock/memory limits and reproducible inference job tracking remain pending.


## Desktop video sampling workflow (CI pending)

- Added a loopback API client method to call the authenticated frame-sampling endpoint with validated bounds.
- Added a separate AVI/MP4-only Sample video frames action to Live Recognition. It uploads the selected video, requests sampling in the background worker and lists persisted frame metadata without claiming ALPR recognition.
- Worker completion restores the page controls after both successful and failed operations.
- Added API-client and Qt smoke assertions for the new workflow. CI has not allocated a runner; no test-pass claim is made.


## Authenticated frame-image preview (CI pending)

- Added `GET /api/v1/assets/{asset_id}/content`, which streams registered image assets only after comparing the on-disk SHA-256 and size with database metadata. Responses use `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`.
- Added a desktop API client for authenticated image retrieval and a selected-frame preview in Live Recognition. Image bytes are fetched on a QThread; the UI displays a scaled preview without reading the storage directory directly.
- Added API streaming, authorization, non-image rejection, client and Qt smoke tests. All new tests remain unverified until a runner-backed CI execution succeeds.


## Reproducible sampling provenance (CI pending)

- Each derived frame asset now stores the source video SHA-256 and exact frame stride, maximum decoded-frame count and maximum sampled-frame count used by the request.
- The sampling API response returns the same configuration so a sampling run can be reconstructed from immutable source bytes and recorded settings.
- Added validation for malformed sampling provenance and tests asserting the database record retains the configuration. CI runner allocation remains blocked.


## Cross-video frame deduplication (CI pending)

- Derived frame storage now uses a global content-addressed path so identical PNG bytes are stored once even when found in separate source videos.
- Backend asset registration merges per-source derivation records (source asset ID, frame index, timestamp and sampling configuration) and records an audit event when a new source is linked.
- Added a backend service test for cross-video deduplication and provenance merging. CI remains unverified because runners have not been allocated.


## Vehicle Detection AI foundation (CI pending)

- Added `src/bdalpr/alpr/detection/vehicle_detection.py` as an independent Vehicle Detection module boundary. It verifies model manifest compatibility, confines model weights to a configured root, checks the on-disk SHA-256 and enforces a maximum artifact size.
- The inference contract accepts an injected predictor adapter and validates bounded image bytes, registered image UUID/hash, declared vehicle labels, finite normalized bounding boxes and confidence values. Successful predictions produce model-version/weights provenance and schema-v1 overlay evidence compatible with the Live Recognition viewer.
- Device selection supports CPU, CUDA and auto modes; unavailable CUDA explicitly falls back to CPU and records the reason. GPU discovery is not treated as proof that a runtime can execute.
- Tests use a clearly named stub predictor to exercise the adapter contract. No production ONNX Runtime adapter, trained weights, licensed training dataset, training/evaluation workflow or measured detection accuracy is included. The Vehicle Detection stage remains unregistered and therefore reports `not_implemented` until those items are delivered and validated.
- New tests: `tests/test_vehicle_detection.py`. Current-source CI must execute them before this milestone is considered tested.


## Vehicle Detection ONNX Runtime adapter (CI pending)

- Added `OnnxRuntimeYoloXPredictor` with lazy ONNX Runtime/NumPy imports and a separately declared `inference` extra. The adapter loads only the weights path already verified by `VehicleDetectionService`.
- The model manifest must explicitly declare one float32 NCHW RGB input, input width/height, zero-to-one normalization, letterbox resize and a YOLOX decoded output tensor. The output tensor is `[N, 5 + class_count]` or `[1, N, 5 + class_count]`; each row contains center-x, center-y, width, height in letterboxed input pixels, objectness probability and per-class probabilities.
- The adapter decodes RGB images with Pillow, rejects images over 50 megapixels before pixel loading, letterboxes to the manifest input size, normalizes to float32, computes objectness × class confidence, applies deterministic class-wise NMS and maps boxes back to normalized coordinates on the original image.
- Candidate count is bounded at 10,000, output detections at 500, ONNX intra/inter-op thread pools default to one thread, and invalid tensor shapes, non-finite values, invalid probabilities and malformed images fail closed.
- CPUExecutionProvider is the default. CUDAExecutionProvider is attempted only when requested/automatic and available; initialization or execution failure recreates a CPU session and records the fallback in stage metrics.
- Added fake-runtime tests for preprocessing, tensor decoding, NMS, source-coordinate mapping, CUDA initialization/runtime fallback, invalid image/tensor and end-to-end Vehicle Detection StageResult integration. These tests exercise adapter logic, not a trained detector.
- The `inference` extra is installed in Windows CI and the Windows release build; PyInstaller explicitly collects ONNX Runtime and NumPy. Current-source workflow evidence is pending.
- No trained weights, real-world dataset, training pipeline, accuracy metrics or default pipeline handler are included. Keep the Vehicle Detection stage unregistered until a licensed model package is evaluated on representative Bangladesh data.


## ONNX adapter hardening and current CI state

- Validated the ONNX graph input/output tensor metadata against the manifest: input must be float32 rank-4 NCHW with matching fixed channel/spatial dimensions (dynamic dimensions are accepted), and output must be float/float16 rank-2 or rank-3 with a matching class dimension.
- Corrected class-wise NMS so the global 500-detection limit does not let the first class starve later classes; retained detections are globally confidence-sorted after per-class suppression.
- Stage metrics now record runtime name/version and architecture alongside model version, weights SHA-256 and the actual selected execution provider. Runtime fallback after an inference failure is reflected in the persisted stage result.
- The optional `inference` extra includes NumPy, ONNX Runtime CPU and Pillow. The Windows EXE/MSI workflow installs it and explicitly collects ONNX Runtime and NumPy in PyInstaller.
- Latest source test commit `99fa4a8fd7ed11c98218f4793ab912e41f5855d8` triggered Windows CI run 49269397262 and release run 49269397452. Both completed as failure with every job reporting `steps=null` and `logs_url=null`; downloadable job logs are unavailable. Recent completed attempts 49269188352/49269188463, 49269213669/49269214704 and 49269397262/49269397452 show the same metadata-only failure. Exact source/test/build result remains unknown.


- Latest ONNX adapter source/test commit `6ee38b26899ab8aa0204b7190ac81be979a8c041` triggered Windows CI run 49269531455 and release run 49269531490. Both completed as failure with no job steps or downloadable logs. No source test totals, Ruff result, PyInstaller output or EXE/MSI artifact evidence is available. Do not mark the adapter tests or release as verified.


- The latest `main` source commit `b71de146f13d66f40933603569dd3411f4c88699` triggered Windows CI run 49269703904 and release run 49269703916. Both completed as failure; all jobs report `steps=null` and `logs_url=null`. The job log endpoint has no downloadable output. This remains an Actions execution/evidence gap; it does not establish whether the new adapter tests pass or fail.


## Model package integrity verification (CI pending)

- Added `src/bdalpr/hub/model_package.py` to load a bounded UTF-8 JSON model manifest (1 MiB maximum), reject duplicate JSON keys and unknown fields, convert supported package formats and validate the typed manifest.
- Added `verify_model_package` to reject unsafe, missing, non-regular and symlink artifact paths; stream SHA-256 for declared model weights and optional training-state files; enforce a 4 GiB default per-file limit; and return the verified digest map.
- Added `tests/test_model_package.py` for valid packages, tampered weights, unsafe paths, duplicate/unknown manifest fields, optional training-state hashes, symlink rejection and file-size limits. These tests have not yet run successfully in Windows CI.
- The low-level verifier validates manifests and artifact hashes only; detached publisher authentication is provided by publisher_trust.py and enforced by the production API registry. Neither layer approves license rights, executes ONNX, or registers a production pipeline handler.
- Documentation: `docs/MODEL_PACKAGE_VERIFICATION.md`.

- Model package verifier source commit `6e1f0e891a93268bce498558cfb1ccf5f27f8931` triggered Windows CI run `49270602003` and release run `49270601999`. Both completed as failure, but every job returned `steps=null` and `logs_url=null`; no runner output or test/build logs are available. The package-verifier tests and installer rebuild are therefore unverified, not confirmed source failures.


## Local model registry and rollback (CI pending)

- Added `src/bdalpr/hub/model_registry.py` with immutable package-version installation, verify-before-copy and post-copy SHA-256 checks, full package-tree symlink/non-regular-file rejection, safe identifiers, version listing, active-version metadata, atomic activation pointer replacement and rollback history.
- Exported `ModelRegistry`, `ModelActivation`, `RegisteredModelVersion` and `ModelRegistryError` from `bdalpr.hub`.
- Added `tests/test_model_registry.py` for version installation/immutability, persisted activation, rollback, tampered artifact rejection, invalid identifiers, missing rollback and symlink rejection.
- The registry is connected to the desktop Model Hub and production API audit events. Production API instances require trusted Ed25519 signatures on install/list/activation/rollback. Per-user RBAC, runtime hot-swap, legal license approval, aggregate package quota and cross-process locking remain future work.
- Documentation: `docs/MODEL_REGISTRY.md`.

- Model registry source commit `429833bc9e8d0b809a64303d568d5e16f6f1b2fe` triggered Windows CI run `49272521074` and release run `49272521116`. Both completed with failure metadata; all jobs have `steps=null` and `logs_url=null`. Direct job-log retrieval returned GitHub `BlobNotFound` (404). Therefore registry tests and EXE/MSI rebuild remain unverified; this does not establish a code-level failure.

- Follow-up hardening after the CI attempt: package identity is rechecked after staged copy, activation verifies package integrity immediately before changing the pointer, interrupted hidden staging directories are ignored by version listing, and an unused import plus a malformed test import line were corrected. These latest fixes are committed after run `49272521074` / `49272521116`; no runner-backed CI result is yet available for the final source state.


## Model Hub API integration (current source; CI pending)

- Added authenticated endpoints to list registered model versions and their persisted active/history state, activate a verified version and roll back to the prior version.
- Every activation/rollback request and outcome is recorded as append-only audit events. The filesystem registry and PostgreSQL audit writes are separate commits; this is an audit trail, not a cross-resource atomic transaction.
- Model ZIP import now reports publisher authentication true only after Ed25519 verification against a locally trusted key; it continues to report license approval false and inference runtime reload false. Signature verification does not approve a license or execute/load the model.
- The Model Hub desktop tab is not yet connected. Shared-token authentication is not per-user RBAC.
- Latest source commit before this integration: 1765d1a8c15d7df769b6010e5d2843af6a96dbb1. Windows CI run 49272876839 and release run 49272876953 have failed metadata-only jobs (steps and log URLs were null); no test or installer output is available.


## Model Hub desktop UI integration (source committed; CI pending)
- Added a desktop Model Hub page for registered version listing, active-version display, per-file hash count/integrity state, publisher-authentication disclosure, and explicit confirmation before activation/rollback.
- The page uses the authenticated loopback API client and performs requests on a QThread; window shutdown waits for the page worker to finish.
- This UI manages registry entries, authenticated ZIP import, and explicit fingerprint-confirmed publisher-key trust. Legal license review, per-user RBAC, runtime hot-swap/model health checks, and cross-resource transaction recovery remain incomplete.
- The UI distinguishes SHA-256 integrity from Ed25519 publisher authentication, requires explicit confirmation against an out-of-band fingerprint before trusting a key, and states that activation does not reload inference.
- Source implementation commit: `4b9cb51ab08e8e60bf8f19e5bd32da0db47599ef`; follow-up safety fixes: `397884e81a4473de197e0ceab1aa28572e6d04b1` and `f95e17f41457fc0968f963a5e568489d3892ee6a`. The follow-up keeps Qt widget reads on the UI thread and disables rollback unless history exists. CI run 49281979966/49281980043 failed with no runner steps/logs; current-source tests and installer remain unverified.


## Model Hub authenticated ZIP import (source committed; CI pending)

- Added authenticated `POST /api/v1/models/import`. The request body is streamed to a temporary ZIP file with a configurable 4 GiB default compressed-upload ceiling; Content-Length and actual received bytes are checked.
- Reuses `safe_extract_archive` with bounded file count, 4 GiB aggregate uncompressed size, 4 GiB per-file limit, compression-ratio limit, traversal/reserved-name/symlink/encryption rejection and atomic extraction publication. The extracted model package is then checked by `verify_model_package` and installed using `ModelRegistry.install`, which verifies again during staged copy.
- Model package verification now rejects undeclared files and unreferenced symlinks; only `manifest.json`, declared weights and optional declared training state are accepted. All retained model artifact bytes are therefore covered by manifest SHA-256 checks.
- Upload and extraction staging use a temporary directory under the managed models root and are removed after success or failure. API records append-only import success/failure audit events; registry and audit persistence remain separate resources, so cross-resource crash recovery is not atomic.
- Model Hub desktop page now offers ZIP selection and runs upload/import in its background QThread. Client streams file chunks and validates the response. Import sets the package ID but does not activate or execute the model.
- API import requires and verifies a trusted Ed25519 signature; it reports publisher authentication true only after verification, while license approval and inference runtime reload remain false. Legal license review, runtime compatibility evaluation, RBAC, package quotas, cross-process locking, dataset import/export and model health checks remain incomplete.
- Regression tests added: `tests/test_model_import_api.py`, expanded `tests/test_model_package.py`, `tests/test_desktop_api_client.py` and `tests/test_desktop_qt.py`. These are source tests only until a runner executes them successfully.
- Source implementation commits: `8eed2db88c6a88b93b5f1d8aad7c82b3535692eb`, `01ad2c8782c46188bb5e39c74a12f6ac1ef136f6`, `afd82c454e0b2e1e4947e856b2315e68f17e22b`, `5088e74f645c11379389916ecad8f0542d8a1c13`, `1261896531ef54948455018c979cc64e4a679eb6`, `1e1201ba34e215caa45a3df6162157a22f1862f6`, `17d4a7f4822c682832e02fa8245091eefb3eb035`, `2cd088118c889c47b6be48da49e623101eb3c8a2`, `898a1f4f3cd0a67bd0c089c250e0a838649b0dc4`. Current-source CI/release evidence must be checked before claiming tests or installers passed.

- Latest import-milestone workflow evidence: Windows CI run 49285587996 and Windows release run 49285588080 for head aee6fe61fb2684556ad5e7a230e249ec83fa6a03 both failed before runner allocation; all jobs report runner_id=0, empty steps and no runner name. Earlier import/test head d52a4e4a2a302d4320c68e1e6764a66bc6af50e8 runs 49285517336/49285517592 show the same runnerless failures. The test outcomes and installer build are unknown, not source failures or successes. The final test adjustment and docs commits are newer than those workflow heads and have not been executed by CI.


## Trusted Ed25519 model publisher signatures (source committed; CI pending)

- Added `publisher-signature.json` detached signature envelope with strict schema and a bounded 16 KiB file limit. Only Ed25519 is accepted.
- Signed payload uses a domain separator and binds the exact `manifest.json` bytes, publisher ID, key ID (SHA-256 of the raw 32-byte Ed25519 public key), and sorted declared-artifact path/SHA-256 map. This prevents envelope identity substitution and binds every model/training-state artifact.
- Added local trust records under `get_app_paths().models / "trusted_publishers"`. Trust records are keyed by SHA-256 key ID and bind publisher ID, algorithm and raw public key. Keys must be trusted out-of-band; keys supplied inside a package are never automatically trusted.
- Added offline commands: `bd-alpr-trust-publisher` for PEM Ed25519 public keys and `bd-alpr-sign-model-package` for package directories. The desktop Model Hub also offers fingerprint inspection and explicit trust confirmation through authenticated API endpoints; it never silently trusts a key. Encrypted private keys prompt for their passphrase; private keys inside the package directory are rejected. The private key is never uploaded.
- Production API creates `ModelRegistry(require_signatures=True)`; import requires a valid trusted signature and registry install/list/activation/rollback reverify it. Revoking a key by removing its trust record causes signature-dependent registry operations to fail closed.
- Added optional `security` extra with `cryptography`; Windows CI and EXE/MSI release dependency installation now include it. Publisher signature tests, offline CLI tests, API tests and registry lifecycle tests are committed.
- A valid signature proves possession of the trusted key and integrity of the signed package only. It does not prove legal ownership, redistribution rights, privacy consent, license approval, model accuracy or safe runtime compatibility. API keeps `license_approved=false`; legal evidence review remains a separate gate.
- Current-source CI/build results are pending. No claim of test or installer success is made for this milestone.


- Latest publisher-trust source workflow pair: Windows CI run 49289468944 and Windows EXE/MSI release run 49289469054 for head `ea2d6cd6e470f7fc9465a1a0d3b5e764c65e8489`. Attempt 1 failed immediately with every job showing `runner_id=0`, empty steps and no runner name; job-log downloads returned BlobNotFound. Both failed jobs were manually re-run as attempt 2; attempt 2 also failed immediately with runner_id=0 and empty steps. Attempt 1 did not execute pytest, Ruff, PostgreSQL integration, PyInstaller, EXE or MSI steps. The later documentation-only commits do not change this source head. All new publisher-signature and trust UI tests remain unverified until a runner executes them.


- Latest source/test commit for this publisher-trust milestone: `1616435eceb6376741593f9011f8c61896d3b2c4`. Windows CI run 49290276373 and Windows EXE/MSI release run 49290276422 both failed immediately on attempt 1 with all jobs reporting runner_id=0, empty steps and no runner name. Failed jobs were re-run; attempt 2 also failed without runner allocation. Attempt 3 also completed as a runnerless failure with runner_id=0 and empty steps. No test, Ruff, PySide6, PostgreSQL, PyInstaller, EXE or MSI result is established. Do not infer source failure or success from these runnerless job conclusions.


## 2026-12-14 — latest CI retry status

- Rechecked the latest main source commit: `74202c6d0240d4d98f796f758b94b70109da5ad1`.
- The current-source Windows CI run `49306247982` and Windows EXE/MSI release run `49306247916` were retried using GitHub's failed-job rerun operation.
- The new attempts were observed queued: Windows tests (windows-2022/windows-2025), PySide6 desktop smoke (windows-2022/windows-2025), PostgreSQL integration, and Windows x64 installer build/verification.
- At the time of this update, the rerun jobs had not completed; no test, lint, PostgreSQL, EXE/MSI or artifact success is claimed. Recheck the runs before treating any result as verified.
- The video decoder still has no hard wall-clock timeout or codec-internal memory limit. Pillow frame cleanup, one decoder thread and the cumulative encoded-output budget do not provide process isolation.


### CI retry outcome update

- The retried attempts for runs `49306247982` (Windows CI) and `49306247916` (EXE/MSI release) have now completed as failures. All five CI jobs and the installer job again report `steps=null` and `logs_url=null`; direct log retrieval returned GitHub `BlobNotFound`.
- These are runner/log availability failures with no executable test/build evidence. Source correctness and installer results remain unknown; do not classify them as code failures or passes.

## 2026-12-15 — Windows CI workflow milestone

- Added a dedicated Windows x64 source-verification workflow at `.github/workflows/windows-ci.yml`.
- It is intentionally read-only with respect to host services, drivers, firewall and security settings.
- It runs the acceptance-policy self-test, full pytest suite, Ruff and always-uploaded diagnostics.
- Current-source runner execution is still pending; no test or release pass is claimed from workflow definition alone.


## 2026-12-16 — Windows x64 packaging host guard

- Inspected latest main before editing: prior head was `c01fcf20f49f4cfd82c8fc554173cd5ad0a696a1`; the branch was clean of concurrent changes during this update.
- Updated `scripts/package_windows.ps1` to require `PROCESSOR_ARCHITECTURE=AMD64`; ARM64 and 32-bit hosts now fail before version checks, test execution or packaging.
- Added `WIN-PACK-008` to requirements and traceability. Exact source commit: `b48265db33f3ab1939008bbca2fd82c1cf2a42aa`; requirements commit: `8631532fc96a1db5f00627e2d1575d41f367c26f`; traceability commit: `10cb655a08b82ec605504690b41bfbfac8f61ecd`.
- Native PowerShell AMD64/ARM64/x86 execution and the full test suite were not run in this automation environment. The current WSL2 host is not a substitute for native Windows validation. Status remains IN PROGRESS.


## 2026-12-18 — Latest PR #6 CI diagnostics (commit f266e19b4eaecf4bcbce347d4227295f622c7ea3)
- Windows CI run 50197312320 and focused workflow run 50197312279 completed with failure; this time jobs did allocate Windows runners and diagnostics were uploaded.
- Diagnostics artifact 17182422293 was downloaded and inspected. Reported exit codes: core pytest 1, Qt pytest 3, Ruff 1. Thus the current source is not verified green; the earlier fixes did not clear all test failures.
- Windows source workflow steps show acceptance-policy self-test and dependency installation succeeded, core tests succeeded in its separate job, Qt GUI smoke failed on both windows-2022 and windows-2025, and Ruff failed in the source verification job. The diagnostics artifact's pytest JUnit and Ruff JSON are available for further targeted triage.
- PostgreSQL job connected successfully, but lint failed. No new EXE/MSI release artifact or native Windows 10/11 acceptance was produced.
- Immediate engineering follow-up: inspect exact pytest JUnit failure details and Qt abort diagnostics, correct Ruff's 46 findings, rerun CI, then proceed to remaining product milestones. Full 14-module trained inference, dataset/training/review/controlled-learning product and production accuracy remain incomplete.


## 2026-12-18 — Additional image and recognition logic source implementation

- Added `src/bdalpr/alpr/image_stages.py`: bounded Pillow image decoding, uncalibrated image-quality heuristics (resolution, luminance, contrast and edge sharpness), conservative auto-contrast/contrast/sharpness derivative creation with source/output SHA-256 and transform metadata, and normalized four-corner perspective rectification. The original image bytes are never overwritten. Corner detection itself is not implemented by this utility.
- Added `tests/test_image_stages.py` covering quality output, derivative integrity, rectification success and invalid geometry/parameter rejection. Tests have not yet been run.
- Added `src/bdalpr/alpr/recognition_logic.py`: strict OCR hypothesis contract, whitespace/dash-only normalization, observed-string ranking with independent-module agreement, disagreement/low-confidence review routing, frame-level temporal vote/consensus, and a fail-closed final decision policy. It does not invent OCR characters or perform OCR inference.
- Auto-accept is blocked unless the caller explicitly marks confidence scores calibrated, all 14 upstream stage statuses are complete, plate validation accepted, confidence/quality pass policy and no review flags remain.
- Added `tests/test_recognition_logic.py` for fusion, disagreement, temporal consensus, incomplete evidence, calibration gate and malformed confidence. Tests have not yet been run.
- Commits: `0d3f14b7c5cb71708d4b02acd1bdf1689bc30261`, `d2438051c7390d76ed8f3a3e2dc936f5330a2ed3`, `43e6df9562c39ecca3160cfcf216321c074a6196`, `658120f049359fbb6fff32bc59a169ae6e62dcd9`, `3628d972d7c11b324f8137f9935302422f17c714`, `d4ada1460fa2e2cc7a61d191c8c8cb5c8b91bc89`.
- These are classical image-processing and evidence-policy utilities, not trained AI modules; they are not yet wired into the default API pipeline. No new tests, end-to-end inference, accuracy or EXE/MSI build is verified in this coding turn.


## 2026-12-18 — Pipeline wiring and ONNX CTC OCR runtime

- Registered classical image-quality, image-enhancement, corner-driven plate rectification, OCR-fusion, temporal-consensus, and evidence-gated final-decision handlers in `src/bdalpr/pipeline/registry.py`. Handler execution still depends on valid input metadata and upstream stages completing; missing/weak evidence routes to review.
- Added optional separate `bangla_ocr` and `digit_ocr` handler registration when independently loaded model adapters are supplied. No fake default model or placeholder prediction is registered.
- Added `src/bdalpr/alpr/ocr/onnx_ctc.py`: lazy ONNX Runtime CPU session loading, safe image decode/preprocessing, configurable model input dimensions/normalization/charset/blank index, CTC greedy repeat/blank decoding, output shape and finite-value checks, model SHA-256 provenance and explicit uncalibrated confidence output. It supports runtime inference only; it does not contain trained Bangla or digit OCR weights, model-specific validation, or accuracy calibration.
- Added `tests/test_onnx_ctc_ocr.py` and expanded `tests/test_pipeline_wired_handlers.py` to cover CTC decoding, tensor preprocessing contract, model provenance, config/output rejection and explicit stage registration. Tests have not been run in this coding pass.
- Commits: `5f8a8327b9be276b7399aedbafe5b40654119942`, `7e10e4406bb8c1b646fa80cb5fb9b403b5961549`, `2149f3859c7618f62bf2a76d15aa6c3a64dd4011`, `df598be1a2a55046875ac2301492b5847d7ceae8`, `7ccc2aa7879b22843461d4b857be56dd13b6ea4e`, `febf5b6367c16eb05a469ba54a9af30ce94f7dde`, `211cd75e775dd1ba3d4234d2f957b887fa8c8e79`, `08501180469a219d58709471397270ffa7b0d6e7`.
- The default pipeline still cannot complete end-to-end ALPR: vehicle tracking, plate detection, corner detection, character detection and trained OCR weights are not supplied/registered by default. The OCR adapter requires actual compatible model packages and exact charset metadata. No end-to-end accuracy, test pass, or new Windows installer is claimed.


## 2026-12-18 — Vehicle tracking implementation

- Added `src/bdalpr/alpr/tracking.py`: normalized detection-box validation, IoU calculation, deterministic greedy one-to-one class-aware association, stable track IDs across nearby frames and bounded short-gap reuse. This is classical IoU tracking, not learned re-identification and not robust long-occlusion identity tracking.
- Registered the vehicle tracking handler in the default 14-stage registry. It consumes upstream/provided frame detections and exposes track IDs, frame references, IoU association and unique-track metrics; it does not generate vehicle detections itself.
- Added `tests/test_vehicle_tracking.py` and expanded `tests/test_pipeline_wired_handlers.py` for box validation, matching behavior, class mismatch and handler evidence. Tests have not been run.
- Commits: `122d7f254be606cde649bac70dba4140990032cb`, `0227634f0b951bca1a18ec9501fc4889f879706e`, `022ed497a696c20f204eb71f280ee0702737e1e3`, `cbf34920a8b235432d241724dc44a59aae5bd635`.


## 2026-12-18 — Character region proposal stage

- Added `src/bdalpr/alpr/character_segmentation.py`: safe plate-crop decode, bounded threshold-based foreground segmentation, connected-component filtering, left-to-right region ordering, normalized box geometry and individual PNG crop outputs. This is a classical proposal algorithm, not a trained Bangla character detector; challenging plate fonts/layouts require human review.
- Registered the `character_detection` pipeline handler. It consumes an explicit plate crop, returns component geometry and base64 crop evidence, and labels the method as non-learned. Empty segmentation is a review outcome, not fabricated character detections.
- Added `tests/test_character_segmentation.py` and extended pipeline handler tests. Tests have not been run.
- Commits: `372782afed4a60f18bee86a5755242fdd906ff4c`, `f1a5d814d36ad1b762e2ea27349f242a08424cff`, `2b7701ddff74d97c40292364e4165e9f01475bfd`, `84455b122844f5d57f129180ba9ae6df2913be50`.


## 2026-12-18 — Manifest-driven ONNX Plate Detection adapter

- Added `src/bdalpr/alpr/plate_detection_onnx.py`: safe bounded image decoding, configurable ONNX tensor names/input dimensions/output layout, confidence threshold, class-aware NMS, normalized plate boxes, bounded detection count, model SHA-256 and runtime/provider provenance. Model confidence is explicitly uncalibrated.
- Added `tests/test_plate_detection_onnx.py` with fake ONNX sessions and synthetic tensors for box scaling, NMS, thresholds, malformed output, model/manifest and input-size rejection. Tests are authored but not executed in this coding pass.
- This is an inference adapter only. It does not ship trained weights, auto-register the plate detection stage or demonstrate Bangladesh plate localization accuracy; a vetted compatible model package and calibration/evaluation are still required.


## 2026-12-18 — Plate detection adapter and pipeline wiring repair

- Added `src/bdalpr/alpr/plate_detection_onnx.py` with manifest-declared ONNX input/output contract, bounded image decode, normalized plate boxes, score filtering, class-aware NMS, model hash and runtime/provider provenance. Confidence remains uncalibrated and no weights are bundled.
- Reworked `src/bdalpr/pipeline/registry.py` to repair malformed literal newline escapes and register available classical handlers, optional plate detector, optional separate CTC OCR engines, tracking, OCR fusion, rule validation, temporal evidence and fail-closed final decision. Vehicle Detection and Corner Detection remain absent without their own model/adapters.
- Fixed literal escaped newline sequences in `src/bdalpr/alpr/ocr/onnx_ctc.py` that made its Python source syntactically invalid; this is a source correction, not test evidence.
- Updated pipeline integration tests and added `tests/test_plate_detection_onnx.py` for fake-session model output, normalized geometry, NMS, malformed tensors, manifest limits and safe image size handling.
- Commits: adapter `3839d18f3145099e10157ebdf1f96dbd98f6bf22`; adapter tests `da1a10f2e3eb31ead87191e8a049734ef68d2d8a`; pipeline registry `15a762433b68e65d853756642a5c3505539457eb`; OCR source correction `cbb2d913d30f7d16ad4ac53ee6f97472fa645619`; integration tests `73ec4ee763408612682d649f6c27e2b8df6a659b`.
- Tests were not executed in this coding pass. No trained plate/vehicle/corner/character/OCR weights, end-to-end ALPR run, accuracy claim or new Windows EXE/MSI is established.


## 2026-12-18 — Windows release CI failure analysis

- Inspected current `main` source state before this documentation-only milestone; recent main includes new ONNX plate detector adapter and pipeline registry wiring, with authored tests explicitly not yet executed in their coding pass.
- Retrieved full available job logs for Windows release run 49810096235, job 153464573598. Setup and dependency install succeeded. Pytest collected 324 tests; two tests are marked failed (`test_bangladesh_plate_validation.py`, `test_desktop_api_client.py`) and Python then fatally aborted in `tests/test_desktop_qt.py::test_model_hub_import_button_uses_background_api_worker` at line 356. Exit code 1; app build, EXE/MSI lifecycle and artifacts skipped.
- Assertion-level tracebacks were not present in fetched log, so root causes remain unresolved. Added WIN-CI-003 to improve actionable failure/crash evidence and maintain the packaging gate.
- This run updated documentation only. No tests rerun, source defect fix, installer build, clean Windows 10/11 acceptance, trained model or accuracy achievement is claimed.
