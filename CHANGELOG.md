## 2026-12-29 — Adapt default video sampling to configured decode budget
- Inspected current main and latest Windows CI evidence before editing. Run 52114984475 / artifact 17977339560 reported 11 failed, 344 passed, 2 skipped in core pytest; Qt exited 3 with fatal abort at tests/test_desktop_qt.py:356; Ruff exited 1 with 67 findings. Packaging was not reached.
- Fixed `src/bdalpr/storage/video_sampling.py`: when `max_sampled_frames` is omitted, its default now adapts to `min(DEFAULT_MAX_SAMPLED_FRAMES, max_decoded_frames)`. Explicit non-positive or over-budget sample limits still raise `ValueError`.
- Added regression test `test_default_sample_limit_adapts_to_smaller_decode_budget`. This addresses the recorded sampling-bound failure without relaxing explicit caller validation. No local tests run on constrained WSL2; Windows CI verification pending. No installer or release acceptance claimed.

## 2026-12-24 — Mixed-script plate digit review guard
- Windows CI run 51348402412 / core job 158637357756 exposed a real validator defect: mixed Bengali/ASCII digits in series and serial fields were normalized to ASCII but the existing `_digit_script_warnings` helper was never called, allowing auto-accept. Applied the helper to both fields; existing regression test expects `REVIEW_REQUIRED` and field-specific warnings. Source committed as 912ce82. Windows CI rerun pending; no test pass or installer success claimed.


## 2026-12-19 — Windows CI console crash diagnostics
- Windows source verification now runs pytest with Python faulthandler enabled and saves pytest/Ruff console output alongside structured reports and exit codes. This aims to preserve assertion tracebacks and native Qt crash details in the always-uploaded artifact. Workflow execution is pending; no tests or installers are claimed passed.

## 2026-12-17 — Windows CI failure diagnostics
- Updated the Windows source workflow to save pytest JUnit XML, Ruff JSON output and explicit exit codes in the always-uploaded diagnostics artifact. This improves failure triage; it does not claim the latest source tests or release build passed.

# Changelog

## 2026-12-14 — CI retry outcome

- The retries of Windows CI run 49306247982 and Windows EXE/MSI release run 49306247916 again completed without runner steps or downloadable logs; job-log retrieval returned BlobNotFound. Test and installer outcomes remain unknown, not passes or confirmed source failures.

## 2026-12-14 — current-source CI retry

- Re-ran failed jobs for Windows CI run 49306247982 and Windows EXE/MSI release run 49306247916. The new attempts entered the queued state; results are pending. No test, lint, installer or artifact success is claimed.
- Hard video decoder process isolation, wall-clock timeout and codec-memory containment remain unimplemented.

## 2026-12-14 — Video frame image cleanup
- Close each decoded Pillow frame immediately after PNG encoding, including encoder-failure paths, to release pixel buffers before decoding the next frame. Added regression coverage; Windows CI execution is pending and no test pass is claimed.

## 2026-12-14 — Windows acceptance policy correction
- Fixed the read-only acceptance probe so only Windows 10/11 x64 is accepted; Windows Server, ARM64, x86 and unknown OS captions are rejected. Added an eight-case self-test and wired it into the Windows release workflow. The workflow now parses the script's JSON output without relying on `$LASTEXITCODE`, which is not set by a successful PowerShell script invocation. Runner execution is pending; no test pass is claimed.

## 2026-12-14 — read-only Windows acceptance probe
- Added `scripts/windows_acceptance_probe.ps1` and `docs/WINDOWS_ACCEPTANCE_PROBE.md` for repeatable Windows 10/11 x64 acceptance preparation. The probe reads CIM, registry and filesystem metadata only; it does not install software or modify services, drivers, firewall or security settings. No native Windows 10/11 acceptance result is claimed by this change.

All notable project changes are recorded here. This project is under active development; entries do not imply a production release.

## 2026-12-14
- Added Ed25519 detached publisher signatures for model packages, a per-user trusted-public-key store, offline signing/trust CLI commands, and fail-closed signature revalidation during registry install/list/activation/rollback. The signed payload binds exact manifest bytes, publisher/key identity and declared artifact SHA-256 values. The desktop Model Hub now inspects PEM public-key fingerprints and requires explicit confirmation against an independently obtained fingerprint before trusting a key. ZIP import requires a key already trusted out-of-band; legal license approval remains separate. Added signing, trust, API, client and Qt regression tests; Windows CI execution is pending.
- Added authenticated streaming ZIP model import to the local API and Model Hub desktop page. Uploads are size-bounded; extraction reuses the hardened ZIP utility; model manifests and declared artifacts are verified; undeclared files, symlinks, traversal, excessive compression ratios and invalid hashes are rejected; verified packages are installed through the immutable registry. Temporary upload/extraction staging is removed on success and failure. Added API/client/Qt regression tests. Windows CI execution is pending.
- Tightened model package verification to reject undeclared files and unreferenced symlinks, ensuring every retained non-manifest file is covered by the package schema and integrity verification. Added regression tests; Windows CI execution is pending.


- Connected the Model & Dataset Hub desktop tab to authenticated model-registry version listing, integrity status, active-version display and explicit activation/rollback confirmation. All API calls run on a background QThread. Publisher signatures, legal license approval, package import, per-user RBAC, runtime hot-swap and CI verification remain pending.


- Added authenticated Model Hub API endpoints for registry version listing, activation and rollback. Activation/rollback intent and outcomes are recorded as append-only audit events. Runtime hot-swap remains disabled; publisher identity/signatures, legal license approval, per-user RBAC, cross-resource transaction recovery, desktop UI integration and runner-backed Windows CI remain pending.


- Added a local immutable model-version registry: verify-before-copy installation, staged package hash re-verification, symlink/non-regular-file rejection, version listing, atomic active-version pointer updates, persisted activation history and rollback. Exported the API, added registry regression tests and documented current limitations (process-local locking, no signature/publisher authentication, no Model Hub UI/runtime hot-swap or production model registration). Windows CI verification remains pending.


- Added strict on-disk model package verification: bounded UTF-8 manifest parsing with duplicate/unknown-field rejection, typed model manifest validation, safe artifact-path checks, streamed SHA-256 verification for weights and optional training state, and a per-file size limit. Added regression tests and documented the limits: no signature/publisher authentication, legal license approval, ONNX execution, or full Model Hub import workflow. Windows CI verification is pending.


- Hardened the ONNX Runtime adapter by validating graph input/output tensor metadata against the manifest, supporting symbolic dynamic dimensions, correcting global detection-cap handling across classes, and recording runtime version/architecture in stage metrics. Added regression coverage for ONNX graph metadata, cross-class NMS fairness and stage-level CUDA-to-CPU fallback. Current Windows CI/release evidence remains unavailable or pending.

- Added an optional ONNX Runtime YOLOX-style Vehicle Detection adapter: manifest-driven RGB letterbox preprocessing, decoded objectness/class-score tensor validation, confidence calculation, deterministic class-wise NMS, normalized source-image boxes, bounded image/candidate/detection limits and one-thread defaults. CUDA provider initialization or execution failure retries on CPU and is recorded in stage metrics. Added fake-runtime unit and service-integration tests; no production weights or dataset are bundled and CI verification is pending.

- Added the first Vehicle Detection AI boundary: verified model-manifest/runtime compatibility and model-weight SHA-256, safe model-root containment, bounded image inputs and detections, declared class/normalized geometry validation, model provenance, CPU fallback and stage overlay evidence. Added adapter-contract tests with a stub predictor. No production model backend or trained weights are included; the pipeline handler remains not_implemented and current-source CI verification is pending.

- Added schema-v1 stage visualization evidence with canonical image-asset UUID and SHA-256 provenance, bounded boxes/polygons/keypoints, strict geometry validation and a non-destructive Pillow overlay renderer. StageResult and API schemas reject evidence on failed, skipped or not_implemented stages. Repository persistence verifies that the referenced asset exists, is an image, has the same SHA-256 and is linked to the processing run's source asset. Live Recognition now offers stage selection and authenticated background image retrieval/rendering; no overlay is fabricated when evidence is absent. Added repository and Qt regression tests; Windows CI verification is pending, and real model-produced overlays remain unavailable until AI handlers are implemented.
- Added Pillow to the desktop optional dependency set because the Live Recognition client renders stage overlays locally.
- Added database-side stage-visualization provenance enforcement and the selectable Live Recognition overlay viewer; current Windows CI/release retries (49261265611/49261265298) produced no job steps or downloadable logs, so tests remain unverified.
- Configured PyAV video stream decoding to one thread by default, reducing decoder parallel fan-out for desktop workloads; added a regression assertion. This is not a hard codec-memory or wall-clock limit. CI verification remains pending.
- Added a cumulative encoded-PNG output-byte budget to AVI/MP4 frame sampling (256 MiB default). The bounded writer rejects output as soon as the encoder exceeds the remaining budget; added regression coverage for cumulative overflow and invalid limits. Current-source CI verification is pending. This does not bound codec-internal memory or decode wall-clock time.
- Added deterministic bounded AVI/MP4 frame sampling: configurable frame stride, strict decoded/sampled frame limits, frame-index/timestamp metadata, PNG output and per-frame SHA-256. Original source stream position is restored; persistence of derived frames and CI verification remain pending.
- Prioritized Windows EXE/MSI delivery and added a PyInstaller onedir build, Inno Setup EXE installer definition, WiX 4 MSI definition, local PowerShell packaging script, and Windows release CI workflow. The workflow is designed to run tests/lint, smoke-test the packaged GUI, exercise EXE/MSI install lifecycle operations, generate SHA-256 checksums and upload artifacts. Build/test evidence is pending; this entry records implementation, not a completed release.
- Reconciled docs/PROJECT_STATE.md against latest main commit cf1cbea09f4ce4f28b94f7b3d61302d70b16a292 and push workflow run 49203117005 (run 291). Job metadata confirms Windows Server 2022/2025 tests and lint, PySide6 desktop smoke on both runners, and PostgreSQL integration completed successfully. The job metadata did not expose test totals; no artifact was published. This is documentation reconciliation only, not a new application feature or release.
- Verified corrected foundation in GitHub Actions run 49186157887: 17/17 tests and Ruff passed on both Windows Server 2022 and 2025.
- Added read-only Windows CIM inventory for OS/build, CPU/core counts, total visible memory and display adapters.
- Added defensive CIM JSON parsing and tests for malformed/unavailable data, single/multiple GPU payloads and non-Windows behavior.
- Integrated Windows CIM display adapters into GPU candidate reporting. WMI AdapterRAM is not treated as verified VRAM.
- Hardened the fixed Windows PowerShell CIM probe: shell disabled, bounded timeout, and no execution-policy override.
- Verified GitHub Actions run 49186771644: 27/27 tests and Ruff passed on both Windows Server 2022 and 2025.
- Added Windows runtime command, selected service, and TCP-listener inventory with explicit-port conflict matching. Verified in GitHub Actions run 49186868651: 36/36 tests and Ruff passed on Windows Server 2022 and 2025. Native Windows 10/11 checks remain outstanding.
- Added the initial optional-PySide6 Windows desktop shell, read-only host health summary, navigation placeholders, refresh action, console entry point and module launch path.
- Documented desktop setup and explicit feature limitations in docs/WINDOWS_DESKTOP_SHELL.md.
- Verified desktop health and optional-dependency error handling in GitHub Actions run 49187213822: 40 passed, 1 optional Qt skip and Ruff passed on both Windows Server 2022 and 2025.
- Added user-scoped application directories and a validated, versioned JSON settings store with a size limit, invalid-file preservation and atomic writes.
- Added Settings tab controls for theme and log level, startup preference loading, and bounded rotating UTF-8 logs for lifecycle events.
- Run 49192758915 passed 55 tests, one optional GUI skip and Ruff on both Windows Server 2022 and 2025; the dedicated PySide6 GUI smoke passed 1/1 on each runner, including background diagnostics inventory. Native Windows 10/11 client acceptance remains outstanding.
- Added BackendService transaction ownership for asset registration, processing runs, stage evidence, human review and audit events.
- Run 49196268807 passed 97 tests, 2 optional skips and Ruff on both Windows Server 2022 and 2025. PostgreSQL 16 integration passed 1/1 and verified service transactions with schema upgrade/downgrade; PySide6 GUI smoke passed 1/1 on both Windows runners.
- Added strict FastAPI request schemas and loopback workflow routes for asset, run, stage, review and audit creation. All workflow write routes require a minimum-length environment-provisioned bearer token with constant-time comparison; per-user RBAC and Windows Credential Manager provisioning remain outstanding.

- Added bearer-token protection for workflow write routes using environment-only BDALPR_API_TOKEN, minimum token length and constant-time comparison. Individual user identity/RBAC is still outstanding.
- Added an atomic human-review-plus-audit service operation; review and audit records share one commit/rollback boundary.
- Added AssetStore with bounded streaming writes, SHA-256, path containment, symlink rejection, fsync and atomic no-overwrite publication. Run 49198166372 verified its tests on both Windows Server runners; API/database ingestion integration, retention and backup/restore remain outstanding.

- Run 49198166372 (run 214) passed 113 tests, 2 optional skips and Ruff on Windows Server 2022 and 2025. PySide6 GUI smoke passed 1/1 on each runner; PostgreSQL 16 integration passed 1/1.
- Run 214 verified bearer-authenticated workflow routes, atomic review/audit commits and AssetStore safety tests. Native Windows 10/11 acceptance, per-user RBAC, transactional file/database ingestion, backup/restore, production AI modules and EXE/MSI installers remain outstanding.

- Added authenticated POST /api/v1/assets/upload with raw request-body streaming, an 8 MiB memory-to-disk spool threshold, Content-Length and actual-byte size checks, and JPEG/PNG/GIF/WebP/AVI/MP4 signature detection. Client MIME and dimensions are not trusted.
- If database registration fails, the ingestion saga attempts hash-guarded cleanup. If cleanup cannot safely remove the file, the API returns the orphan relative path, SHA-256 and size for manual reconciliation.
- Run 49199795441 (run 239) passed 124 tests, 2 optional skips and Ruff on Windows Server 2022/2025; PySide6 GUI smoke passed 1/1 on each runner; PostgreSQL 16 integration passed 1/1.
- Automated orphan reconciliation, full media decoding, retention, encrypted backup/restore, native Windows 10/11 acceptance, production AI modules and EXE/MSI packaging remain outstanding.

- Added read-only AssetReconciliationService and authenticated GET /api/v1/assets/reconciliation?limit=100. It compares SHA-256/size and relative paths, reporting matches, orphan files, missing records, modified files, temporary writes, unsafe paths and scan errors. It never deletes or modifies data.
- Run 49200600577 (run 247) passed 129 tests, 2 optional skips and Ruff on Windows Server 2022/2025; PostgreSQL 16 integration and PySide6 GUI smoke passed.
- Scheduled reconciliation, explicit-approval cleanup, full media decoding, retention, backup/restore, native Windows 10/11 acceptance, production AI modules and EXE/MSI packaging remain outstanding.

- Added the first executable 14-stage pipeline foundation: immutable module/result contracts, explicit dependency graph, independent handler registration, confidence/quality validation, processing timing, exception isolation, and fail-closed downstream dependency handling. Missing AI handlers report not_implemented rather than fabricated success. Added unit tests; Windows CI evidence is pending.
- Updated README, project state, roadmap and requirement traceability to distinguish this orchestration foundation from the still-unimplemented/training-pending AI models and full product workflows.
- Added dataset/model package manifest validation contracts for license metadata, hashes, safe relative paths, runtime/architecture declarations, preprocessing/input/output schemas, optional training-state metadata, archive traversal/symlink rejection and group-level split-leakage detection. Metadata validation tests are awaiting CI; actual archive extraction, byte-level hashing/signature verification and import/export remain pending.
- Added an authenticated GET /api/v1/pipeline/modules catalogue endpoint and an initial desktop AI Pipeline tab with 14 module rows and per-module View detail dialogs. All modules continue to report NOT IMPLEMENTED until real model handlers exist; UI/API tests await a successful CI runner.
- Added deterministic group-level dataset split assignment with ratio validation and minimum non-empty split guarantees. New tests await CI verification.
- Added two-version in-place upgrade checks to the Windows release workflow for both Inno Setup EXE and WiX MSI. This upgrade test is defined but not yet verified.
- Implemented the first domain-specific ALPR stage: a conservative Bangladesh two-line registration-mark syntax validator, Bengali digit normalization, series/serial bounds, catalogue-aware review routing, and an OCR-Fusion-to-validation pipeline handler. This is a rule-based baseline, not a trained model or BRTA registration lookup; authoritative area/class catalogues and legacy/special formats remain pending. Tests are awaiting CI execution.
- Added versioned Bangladesh Government Press Gazette 2022 Schedule 6/7 reference data: all 72 registration-area labels, 31 Bengali class symbols, explicit metro aliases, class-specific series bounds and review-only reserved 01–10 series handling.
- Added bounded model/dataset ZIP extraction: rejects traversal, duplicate/unsafe paths, symlinks, Windows reserved names, encrypted entries, oversized files/archives and suspicious compression ratios; verifies manifest-provided SHA-256 values and publishes only after successful checks. Archive tests are committed but awaiting CI.


## 2026-12-14 — verification reconciliation
- Re-read the latest main branch and all required project/release documents. Confirmed the latest source commit before this documentation update was `cc9197f52af4cc7e05237b1b93f42925d3929fd0`.
- Reconciled `docs/PROJECT_STATE.md` and `docs/WINDOWS_RELEASE_PLAN.md` with the verified Windows Server 2022 installer run: 147 passed, 2 skipped, Ruff passed, EXE/MSI lifecycle and MSI repair passed, and artifact upload succeeded. Corrected the MSI toolchain reference to WiX Toolset v5.
- Retried Windows CI run 49210250062 and release run 49210250144. Both retries failed before runner allocation (`runner_id=0`, no runner name, no steps/logs); no new source-test result was produced. Pipeline, validator, hub, UI/API and upgrade tests remain unverified.
- Next implementation milestone remains transactional persistence of complete pipeline reports and per-stage structured evidence, followed by validated image inference. This documentation update does not claim those features are implemented.


## 2026-12-14 — transactional pipeline report persistence

- Added Alembic migration `0002_pipeline_report_payloads` with durable per-stage structured data/metrics and explicit `not_implemented` status support.
- Added canonical 14-stage report validation and atomic persistence of all stage rows, run terminal status/timestamps and the audit event.
- Added authenticated API routes to submit complete pipeline reports, list recent processing runs and retrieve complete run/stage evidence.
- Extended single-stage recording to persist structured data and metrics; bounded each stage's JSON payload to 512 KiB and reject non-finite JSON values.
- Added migration, service and API tests for persistence, history, incomplete/duplicate report rejection and transaction rollback. These tests are committed but have not yet passed CI.
- This milestone does not connect the PipelineRunner to the API, perform image inference or connect the desktop Live Recognition page. All 13 model handlers remain unimplemented; the Bangladesh format validator remains rule-based.

- CI run 49223494771 and Windows release run 49223494849 were retried; every job again failed before runner allocation (`runner_id=0`, no steps or logs). No new test or installer verification result is available.

- Added authenticated `POST /api/v1/runs/{run_id}/execute` to invoke the actual dependency-aware PipelineRunner and persist its 14-stage report. With current default registry, it correctly records one missing vehicle-detection handler and 13 downstream skipped stages; this is not image inference.
- Added API coverage for execution and persisted stage history. CI remains unverified because GitHub Actions jobs still fail before runner allocation.

- Latest source commit `312cc83326d59609f5f8bf67887381593a29cace` triggered Windows CI run 49223981996 and installer run 49223982001. Both failed before runner allocation (`runner_id=0`, no steps/logs); all new tests remain unverified.

## 2026-12-14 — Desktop Live Recognition workflow integration

- Added an authenticated loopback API client for streamed image/video upload, run creation, pipeline execution, run history and run detail retrieval.
- Added a Windows desktop Live Recognition page with file selection, background QThread requests, persisted run history and per-stage status/confidence/quality/time/model inspection.
- The client reads the shared current-user Windows Credential Manager token when available; an optional pasted token is session-only. API destinations are restricted to loopback hosts.
- Added HTTPX to the desktop optional dependencies and tests for loopback URL validation, bearer headers, bounded streaming upload, request ordering and the Qt navigation page.
- This UI is orchestration only. Current default runs still return not_implemented/skipped because trained detection/OCR handlers are not registered; camera capture and model-backed recognition remain outstanding.
- New tests and desktop integration have not yet been verified by a successful CI runner.

## 2026-12-14 — Video ingestion decoder validation

- Added PyAV to the optional backend dependencies for AVI/MP4 decoding.
- Video ingestion now verifies decoder container format against the detected file signature, requires a video stream, rejects missing/oversized declared dimensions before decoding, decodes the first frame and rejects invalid or over-50-megapixel decoded frames.
- Decoder-derived frame dimensions and positive duration are persisted as media metadata; client-supplied MIME/dimensions remain untrusted.
- Added tests for MP4/AVI metadata, first-frame decoding, empty streams, empty frame sequences, oversized frames, container/signature mismatch and missing decoder dependency.
- This milestone validates the first frame only; it does not scan every frame, provide malware scanning or perform ALPR inference.
- New tests await successful runner-backed CI; no test pass is claimed.


## 2026-12-15 — Windows source-verification workflow

- Added `.github/workflows/windows-ci.yml` for Windows x64 source verification before packaging.
- The workflow runs the eight-case read-only Windows acceptance-policy self-test, installs Windows test dependencies, runs the full test suite and Ruff, and uploads probe/commit diagnostics even on failure.
- Added `docs/WINDOWS_CI.md` and requirement `WIN-CI-001` with traceability.
- No CI pass is claimed until GitHub allocates a Windows runner and exposes step-level evidence.


## 2026-12-16 — Windows x64 packaging host guard

- Corrected the local PowerShell packaging preflight to accept only AMD64/x64 Windows hosts. ARM64 and 32-bit hosts are rejected because the release target and installer payload are x64.
- Added requirement WIN-PACK-008 and traceability. Native Windows execution of the host-architecture matrix is still pending; no test pass is claimed.


## 2026-12-18 — Windows CI failure evidence review

- Retrieved job logs for failed Windows release run 49810096235 (job 153464573598). Runner allocation, checkout, acceptance-policy self-test, Python/.NET/Inno Setup preparation and dependency installation succeeded.
- Pytest collected 324 tests. The log shows a failure in `tests/test_bangladesh_plate_validation.py` and one in `tests/test_desktop_api_client.py`, followed by a fatal Python abort in `tests/test_desktop_qt.py::test_model_hub_import_button_uses_background_api_worker` (line 356). The process exited 1; downstream packaging, installer lifecycle and artifact steps were skipped.
- Full assertion tracebacks were not present in the fetched log segment, so the two assertion root causes remain unknown. This run is failure evidence only, not a passing test or release.
- Added WIN-CI-003 to require actionable failure/crash diagnostics and to keep packaging blocked on failed tests. No application code fix is claimed.

## 2026-12-20 — Windows CI diagnostics artifact review
- Inspected diagnostics artifact for run 50493951217/job 155802508084 at tested commit 8bbebc6339f2556da76c926bf70fec75ce4056c. Pytest collected 363 tests, failed in Bangladesh plate validation and desktop API client, then fatally aborted at tests/test_desktop_qt.py:356 in the Model Hub background-worker test (exit 3). JUnit XML was not produced after fatal abort.
- Ruff exited 1; its JSON report contains multiple lint findings. Assertion root tracebacks remain unavailable. No source fix, test pass or installer pass is claimed.
- Windows Server 2022 x64 probe passed architecture/free-space/read-only checks but correctly rejected Windows 10/11 client-family acceptance. Native client tests remain pending.

## 2026-12-22 — Isolated Windows core and Qt test diagnostics
- Split source verification into separate non-Qt and Qt pytest processes, each with independent console output and JUnit report, and persist each exit code across GitHub Actions steps. Ruff remains part of the final verification gate; any core, Qt or lint failure blocks packaging. Workflow execution and report artifacts are pending; no tests or installers are claimed passed.

## 2026-12-23 — Fail closed on uncalibrated recognition confidence
- Final Decision now adds `confidence_not_calibrated` and requires human review unless the caller explicitly confirms a validated calibration state. Added calibrated acceptance to the passing-policy test. This is a policy guard only; no calibration artifact, production model calibration or accuracy result is claimed. CI verification pending.

## 2026-12-25 — Correct publisher-key non-ASCII regression fixture
- Inspected latest main and downloaded Windows CI diagnostics artifact 17770672643 from run 51593953326, tested commit 912ce82. The publisher-key test supplied literal ASCII `\\xff` rather than byte `0xFF`, so the intended decode failure was never exercised and the test attempted a network call. Corrected fixture to `b"\\xff"` (single Python escape, byte value 255). This is a test-fixture correction, not an API implementation change. CI rerun pending; no test pass claimed.


## 2026-12-27 — Continue Windows diagnostics after core test failures
- Inspected current main, requirements, traceability, project state, CI/release workflows and read-only acceptance probe. Latest prior CI run 51794584129 failed in the non-Qt core suite; Qt tests and Ruff were skipped by GitHub Actions default step conditions despite the workflow intending separate diagnostics.
- Updated `.github/workflows/windows-ci.yml`: dependency installation has an explicit step id; Qt test and Ruff/gate steps now use `if: always()` conditioned on successful dependency installation. This preserves the setup-failure boundary while collecting Qt and Ruff evidence after core test failures. The final gate still fails if core, Qt or Ruff fails.
- Added WIN-CI-007 and traceability. Source workflow change committed as 992d40c324a558d551ee6432d1d502f9f5e5d185. No local Windows execution, new CI artifact, test pass, installer or clean Windows 10/11 acceptance is claimed.


## 2026-12-28 — Windows CI diagnostics verified after core and Qt failure
- Inspected latest main before the run: documentation commit 706f0f9c15fa488b7ddcb9e4b9266bccdc33bfbe. Retrieved Windows CI run 52114984475 / job 161146400172 and downloaded artifact 17977339560; ZIP SHA-256 `e4dab863b24339096781912079683921e82db04aa563bd176586ff230630fee0`.
- Verified independent execution: core pytest exit 1; isolated Qt suite exit 3 with fatal abort at tests/test_desktop_qt.py:356; Ruff ran and exited 1; diagnostics upload succeeded with 9 files. Core result: 11 failed, 344 passed, 2 skipped. Ruff JSON contains 67 findings.
- Core failures include empty-token OCR charset validation, YOLOX decoding/NMS (3), duplicate vehicle_tracking registration (2), unimplemented-stage status, ONNX plate detection decoding/NMS (2), empty vehicle detection warning, and video sampling bound default. No source defect changed in this run; root causes need targeted inspection and fixes.
- Windows probe evidence: Windows Server 2022 Datacenter x64, 15.99 GiB RAM, 78.17 GiB free on C:. x64/free-space/read-only checks passed; supported Windows 10/11 client-family check correctly rejected Server. This is not Windows 10/11 client acceptance.
- Workflow diagnostics milestone verified, source verification remains failed, packaging not reached. No EXE/MSI artifacts or final release claimed.

## 2026-12-30 — Require Windows workstation product type in acceptance probe
- Inspected current `main` at `33abf1525673aad847d28b841badc86c1ad7bbcb`, repository metadata, latest project state, requirements, traceability, changelog, Windows CI/release workflows, packaging plan and probe script before editing. Repository is public, default branch `main`.
- Hardened `scripts/windows_acceptance_probe.ps1`: platform acceptance now requires Windows 10/11 caption, `X64` architecture, and `Win32_OperatingSystem.ProductType=1` (workstation). Probe output includes `os_product_type`; self-test expanded from 8 to 9 policy cases and explicitly rejects a domain-controller product type in addition to Server, ARM64, x86 and unknown OS.
- Source commit `f44fc6883baef9e24d18260e88d465e266575971`. This is read-only detection/policy only; no host changes. No PowerShell test executed locally and no Windows runner result available yet. No installer, Windows 10/11 client acceptance or release pass claimed.

## 2026-12-30 — Synchronize release workflow with expanded Windows probe self-test
- New Windows CI run `52760566078` passed the acceptance-policy self-test after the probe expanded to 9 cases. Release run `52760566000` failed at its preflight because `.github/workflows/windows-release.yml` still required exactly 8 cases; all dependency/test/packaging steps were skipped.
- Corrected the release workflow expected case count from 8 to 9 in commit `37df8472b735ebd145f355b7319ebe6df71dbe0d`. This is a workflow consistency correction, not an installer build. Corrected release rerun pending; no test suite, EXE/MSI, or clean Windows 10/11 client acceptance claimed.


## 2026-12-31 — Synchronize Windows CI acceptance policy case count
- Inspected latest `main` (documentation commit `2893d9909c8d305fb5ad6067794de8b63b888202`), probe, CI/release workflows and project state before editing. The probe and release workflow expected 9 policy cases, but Windows CI still expected 8, so a source push would fail CI preflight before tests.
- Updated `.github/workflows/windows-ci.yml` to expect 9 cases and describe the 9-case self-test. Workflow commit `384aa349ddde962590b183406e9299434b121478`.
- This is a workflow consistency fix only. No native test run was executed in this turn; Windows CI, pytest/Qt/Ruff, PyInstaller, EXE/MSI, lifecycle and clean Windows 10/11 client acceptance remain unverified.

## 2026-12-31 — Correct CI self-test numeric guard after source review
- Follow-up inspection of the committed workflow found the initial edit changed the failure message to 9 but left the actual `@($result.cases).Count -ne 8` comparison unchanged. Corrected the numeric guard itself to 9 in `.github/workflows/windows-ci.yml`, commit `3088276efd2db4f0257751d6d3dd6f6afc734928`.
- The earlier commit `384aa349ddde962590b183406e9299434b121478` is superseded by this exact guard correction. No runner execution or tests are claimed yet.

## 2027-01-01 — Target two Ruff findings in temporal OCR consensus
- Inspected current main source and Windows CI run 52974890906. Downloaded diagnostics artifact 18334340759 (SHA-256 `75718b727cf015b6bbe58cfbd8803416ac969c31bac8baf5268d2fbadd106026`): core pytest 10 failed, 346 passed, 2 skipped; Qt exited 3 with fatal abort at `tests/test_desktop_qt.py:356`; Ruff reported 67 findings.
- Updated `src/bdalpr/alpr/recognition_logic.py`: moved `Sequence` to `collections.abc` and replaced sorting all temporal vote counts with `max()`, preserving the original vote-count and lexical tie-break key. Source commit `77f4be571bbdee30a5783da285e736902e1b05b2`.
- No local tests run on constrained Ubuntu 26.04 WSL2. Targeted test and Windows CI verification are pending; the remaining Ruff findings and other source/Qt failures are not claimed fixed. No EXE/MSI build or Windows 10/11 client acceptance claimed.

## 2027-01-02 — Add deterministic temporal OCR tie-break regression
- Added a focused test asserting that equal-vote temporal candidates retain the existing lexical winner and still route disagreement to review.
- The preceding source change uses `max()` with the same `(vote_count, lexical_text)` key as the previous descending sort. Test execution is pending Windows CI; no test or release pass is claimed.
