# BD-ALPR Autonomous Learning AI — Roadmap

The final scope is the complete integrated product, not only the Windows installers. Every phase must preserve all requirements in REQUIREMENTS.md and ALL_IN_ONE_AUTOMATION_REQUIREMENTS.md.

## Phase 1 — Windows delivery foundation
- [x] PyInstaller onedir build definition.
- [x] Inno Setup EXE and WiX MSI definitions.
- [x] CI workflow for tests, build, install lifecycle and checksums.
- [ ] Resolve actual CI failures and verify EXE/MSI artifacts.
- [ ] Verify fresh install, launch, repair, upgrade and uninstall.
- [ ] Native clean-machine Windows 10 and Windows 11 x64 acceptance.
- [ ] Code signing only after an authorized certificate is provisioned.

## Phase 2 — Pipeline execution foundation
- [x] Define all 14 module identities and dependency graph.
- [x] Add immutable stage contracts, bounded confidence/quality, timing and explicit missing-handler state.
- [x] Add dependency-aware runner that isolates module errors and blocks downstream false success.
- [ ] Pass new pipeline tests in Windows CI.
- [x] Add transactional persistence for complete 14-stage reports, per-stage structured data/metrics and explicit not_implemented states; add authenticated run-history and run-detail API endpoints (CI verification pending).
- [x] Expose the 14-module catalogue through authenticated API and an initial desktop AI Pipeline page with View details (CI verification pending).
- [x] Add an authenticated execution endpoint that invokes the actual dependency-aware PipelineRunner and persists all 14 honest stage results; CI verification pending.
- [ ] Register trained model handlers and execute model-backed inference jobs through the API.
- [x] Connect the desktop Live Recognition page to authenticated media upload, pipeline execution and persisted run history (Windows CI verification pending).
- [x] Verify still-image decoding and AVI/MP4 container plus first-frame decoding during ingestion (CI verification pending).
- [x] Add bounded deterministic AVI/MP4 frame sampling with stable frame indices, timestamps when supplied by the decoder, PNG bytes and SHA-256 (CI verification pending).
- [x] Add storage-layer persistence for sampled PNG frames with source provenance, content-addressed deduplication, byte limits, retry-safe compensation and recorded sampling configuration/source hash (CI verification pending). 
- [x] Expose bounded video frame sampling and derived-frame persistence through authenticated API (CI verification pending). 
- [x] Add desktop AVI/MP4 sampling action, persisted frame metadata table and authenticated hash-verified selected-frame preview (CI verification pending).
- [x] Enforce a cumulative encoded-PNG output-byte budget during frame sampling (256 MiB default; CI verification pending).
- [x] Configure PyAV video decoding to one thread by default to reduce decoder fan-out (CI verification pending).
- [x] Close each decoded Pillow frame immediately after PNG encoding, including encoder-failure paths, and add cleanup regression tests (current-source Windows CI verification pending).
- [x] Define schema-v1 normalized-coordinate stage visualization evidence (canonical image-asset UUID + SHA-256, bounded boxes/polygons/keypoints), reject malformed/out-of-bounds geometry and disallow evidence on skipped/not_implemented/failed stages; add Pillow overlay renderer.
- [x] Validate visual evidence references inside the persistence transaction against an existing registered image asset and its SHA-256; reject missing assets, non-image assets, hash mismatches and assets not provenance-linked to the processing run.
- [x] Add selectable stage evidence in Live Recognition; retrieve the image through the authenticated content API, verify SHA-256 and render overlays on a background worker. No fake overlays for stages without evidence.
- [x] Add spawned-process isolation and a parent-enforced 20-second wall-clock timeout for authenticated video frame sampling; bound the worker input snapshot to 512 MiB (CI verification pending).
- [x] Apply a Windows Job Object kill-on-close policy and 2 GiB per-process memory ceiling to the isolated frame-sampling worker (CI verification pending).
- [x] Isolate upload-time AVI/MP4 first-frame inspection in the spawned decoder worker with bounded input, timeout and Windows Job Object memory policy (CI verification pending).\n- [ ] Verify API/repository/desktop tests in a successful Windows CI run and add reproducible inference job records.

## Phase 3 — Data, dataset and model lifecycle
- [x] Add dataset/model manifest validation contracts, group-level split-leakage checks and deterministic group split assignment.
- [ ] Dataset file import, annotation formats, label maps, split generation and version manifests.
- [ ] Leakage-controlled train/validation/test split by vehicle, video, camera and location.
- [ ] Independent model configuration, weights, training state and evaluation history per module.
- [ ] Training queue, pause/resume/stop, checkpoints, logs and resource limits.
- [x] Implement authenticated streaming model ZIP import, bounded safe extraction, manifest/artifact SHA-256 verification, undeclared-file rejection and immutable registry installation (Windows CI pending).
- [x] Verify trusted Ed25519 publisher signatures against explicitly provisioned local public keys (CI pending).
- [ ] Review legal license evidence and implement model export plus dataset archive import/export.
- [ ] Model registry, compatibility validation, comparison, promotion and rollback.
- [ ] Universal model/dataset package import/export with integrity and license checks.

## Phase 4 — Fourteen AI modules
Implement and measure each module independently. A conservative rule-based Bangladesh format validator is wired after OCR Fusion, backed by the 72 Schedule 6 area labels and 31 Schedule 7 class symbols from the 2022 Gazette; it is not a trained OCR model, and historical/special profiles remain pending:
1. Vehicle Detection AI.
2. Vehicle Tracking AI.
3. Plate Detection AI.
4. Plate Corner Detection AI.
5. Plate Rectification.
6. Image Quality AI.
7. Image Enhancement AI (preserve character evidence; no hallucination).
8. Character Detection AI.
9. Bangla OCR AI.
10. Digit OCR AI.
11. OCR Fusion AI.
12. Bangladesh Plate Validation AI (including historical and exception formats).
13. Temporal Recognition AI.
14. Final Decision Engine.

Each module requires its own model/config/dataset/version, training and evaluation records, confidence/quality, visualization, warnings/errors, processing time and human-correction route. Candidate architectures are not assumed to be trained or accurate until measured.

## Phase 5 — Review and controlled learning
- [ ] Review decisions: Approve, Correct, Reject, Need Review.
- [ ] Route scores below calibrated 95% policy threshold, quality failures, disagreement, drift and unsupported formats to review.
- [ ] Only verified human corrections/trusted labels enter supervised training.
- [ ] Retraining requires independent evaluation, approval, versioning, deployment history and rollback.
- [ ] Record immutable audit trail for decisions and model lifecycle actions.

## Phase 6 — Unified product experience
- [ ] Complete the remaining 15 dashboard areas/pages; the initial AI Pipeline page and 14 module View dialogs are implemented but await CI verification.
- [x] Desktop image/video file upload and persisted stage-status/detail inspection (CI verification pending).
- [ ] Camera capture and model-backed live inference; stage-by-stage evidence preview UI is implemented and awaits runner-backed CI plus real model outputs.
- [ ] Training Center, Learning Center, Human Review, Dataset Manager and Universal Model Hub.
- [ ] Performance analytics, diagnostics, logs/audit, settings and notifications.
- [ ] Adaptive CPU/GPU runtime selection only after backend compatibility checks.
- [ ] Per-user identity/RBAC, secure secret handling and authenticated API groups.
- [ ] Backup, restore, retention, crash recovery and operational self-tests.

## Phase 7 — Production acceptance
- [ ] Full-plate exact match, CER/WER, detection/tracking metrics and false auto-accept rate measured on licensed leakage-controlled data.
- [ ] End-to-end performance, resource, reliability and security tests.
- [ ] Windows 10/11 x64 install/upgrade/repair/rollback/uninstall and offline behavior.
- [ ] Evidence-backed requirement traceability and release documentation.

## Deferred platform packaging
Linux DEB/RPM/AppImage, macOS DMG/PKG, Docker/VPS/cloud, web hosting and mobile clients remain deferred until the Windows-first product requirements are implemented and accepted. Shared architecture must remain portable; do not create separate business logic per OS.


## Phase 3 — First independently packaged AI module

- [x] Define the Vehicle Detection predictor adapter and normalized output contract.
- [x] Verify model manifest compatibility, safe artifact-root containment and model-weight SHA-256 before inference.
- [x] Bound image input and detection output; validate declared classes, confidence and normalized boxes.
- [x] Emit model/version/device provenance and stage overlay evidence; select CPU safely when CUDA is unavailable.
- [ ] Add and license-review a production inference backend and representative vehicle dataset.
- [ ] Train/evaluate on leakage-controlled Bangladesh data and record precision, recall, mAP and latency.
- [ ] Register the handler only after a real model package and runtime pass compatibility and acceptance tests.


## Vehicle Detection — ONNX Runtime inference adapter

- [x] Add a separately installable ONNX Runtime CPU inference extra for Windows x64.
- [x] Implement manifest-declared RGB/NCHW letterbox preprocessing.
- [x] Decode declared YOLOX-style objectness/class-probability output tensors.
- [x] Add deterministic class-wise NMS and original-image coordinate restoration.
- [x] Add CUDA provider initialization/execution fallback to CPU with recorded reason.
- [x] Bound decoded image pixels, tensor candidate count, detections and ONNX thread pools.
- [ ] Verify adapter tests and EXE/MSI packaging in a runner-backed Windows CI run.
- [ ] Obtain a licensed Bangladesh vehicle dataset and a checkpoint with redistribution rights.
- [ ] Train/evaluate a real detector, record mAP/precision/recall/latency and calibrate confidence.
- [ ] Register the Vehicle Detection handler only after model and dataset acceptance.


- [x] Validate ONNX graph tensor names, data types, ranks and fixed manifest dimensions before inference.
- [x] Use deterministic class-wise NMS without class-order starvation under the global detection cap.
- [x] Record ONNX Runtime version and actual execution-provider fallback in stage metrics.


## Model package integrity foundation

- [x] Parse bounded model package JSON manifests with duplicate-key and unknown-field rejection.
- [x] Validate typed model package metadata and safe declared artifact paths.
- [x] Stream and verify model weights and optional training-state SHA-256 values with per-file size limits.
- [x] Verify model package Ed25519 signatures and trusted publisher identity (CI pending).
- [x] Expose hash-verified registry version listing, active-version state, activation and rollback through authenticated API endpoints with append-only audit intent/outcome events (runtime hot-swap remains disabled; Windows CI verification pending).
- [ ] Verify the new package verifier tests in a runner-backed Windows CI execution.


## Local model registry foundation

- [x] Install verified model packages into immutable package/version directories using a staging copy and post-copy hash verification.
- [x] Reject symlinks and non-regular files throughout registered package trees.
- [x] List and re-verify registered versions before exposing them to callers.
- [x] Persist active model version and rollback history using atomic pointer replacement.
- [x] Add rollback to the most recently active prior version, verifying its artifacts before activation.
- [x] Add trusted publisher signatures and signature revalidation across registry lifecycle (CI pending).
- [ ] Add legal license evidence review.
- [ ] Add cross-process locking, aggregate storage quotas, retention and crash-recovery cleanup.
- [ ] Connect registry API to the Model Hub desktop UI with background workers and explicit confirmation for activation/rollback.
- [ ] Add per-user RBAC and transactional audit/registry recovery; current API uses a shared local bearer identity and separate filesystem/database commits.
- [ ] Verify registry tests in a runner-backed Windows CI run.


## Model Hub desktop lifecycle page
- [x] Add a Model Hub desktop page for registered model version listing, SHA-256 verification status, active pointer, and explicit activation/rollback confirmation through authenticated local API calls on a background worker (runner-backed CI pending).
- [x] Add safe authenticated model ZIP import/staging, package verification and immutable registry installation (Windows CI pending).
- [x] Add publisher signature verification and signature revalidation across registry install/list/activation/rollback (CI pending).
- [ ] Add legal license review, per-user authorization, model compatibility/health checks before activation.
- [ ] Add controlled runtime loading/hot-swap only after compatibility and health checks are enforced.
