# Requirements Register

Statuses: NOT STARTED, IN PROGRESS, IMPLEMENTED, TESTED, BLOCKED, NOT APPLICABLE. TESTED requires evidence.

## Windows packaging and release
- WIN-PACK-001: Produce a standalone Windows x64 desktop executable that bundles the required Python and Qt runtime dependencies.
- WIN-PACK-002: Produce an EXE setup installer for the same application payload.
- WIN-PACK-003: Produce an x64 MSI installer from the same application payload and version.
- WIN-PACK-004: Support installation to Program Files, Start Menu shortcuts, repair/upgrade and clean uninstall without deleting user data.
- WIN-PACK-005: Generate SHA-256 checksums and retain release artifacts in CI.
- WIN-PACK-006: Verify fresh installation and application launch on clean Windows 10 and Windows 11 x64 systems.
- WIN-PACK-007: Sign installers only when an authorized code-signing identity is available.
- WIN-ACC-001: Provide a read-only Windows acceptance probe that records OS/build, x64 architecture, memory, free space, and optional installed-version evidence without changing system state.
- WIN-PACK-008: The local Windows packaging script must reject ARM64 and 32-bit hosts and run only on AMD64/x64, matching the Windows x64 release target.

## Windows desktop shell
- DESKTOP-001: Provide a launchable Windows desktop shell with startup/shutdown lifecycle, host health summary, navigation, settings/log integration and explicit feature readiness states. The initial shell must not imply that unimplemented ALPR features are operational.

## Core platform
- CORE-001: Deliver a universal, cross-platform AI development platform.
- CORE-002: BD-ALPR is the first application hosted by the platform.
- CORE-003: Preserve original inputs and complete processing/audit history.
- CORE-004: Every pipeline stage exposes output, status, metrics, warnings, model version, and processing time where applicable.
- CORE-005: Failed or uncertain upstream stages must not be represented as successful downstream stages.

## Environment and compute
- ENV-001: Detect OS, architecture, CPU, RAM, GPU/VRAM, drivers, storage, and free space; the parent requirement remains IN PROGRESS until all supported-platform probes and runtime checks are complete.
- ENV-001a: Detect OS, release, architecture, processor label, logical CPU count, and best-effort total RAM.
- ENV-001b: Report total, used, and free capacity for the filesystem containing a selected path; report unavailable measurements safely.
- ENV-001c: Discover GPU candidates using available read-only OS utilities and clearly label vendor/backend candidates as unverified.
- ENV-001d: Collect GPU model, driver, and VRAM details where reliable system utilities expose them; unsupported fields remain unknown.
- ENV-001e: Verify CUDA, ROCm, Apple MPS, Intel backend, and CPU runtime compatibility separately from hardware discovery.
- ENV-001g: Inventory relevant runtime/tool executables by presence and path without treating availability as framework compatibility.
- ENV-001h: Inventory selected Windows service states and TCP listening endpoints; report conflicts only against explicitly configured application-required ports. Probes must remain read-only.
- ENV-002: Provide online and offline installation paths where technically supported.
- COMPUTE-001: Select supported CUDA, ROCm, Apple MPS, Intel backend, or CPU fallback only after compatibility checks.
- COMPUTE-002: Adapt batch size, workers, precision, and resource use to available hardware.
- COMPUTE-003: Support checkpointing and recoverable training jobs.

## Universal model and dataset packages
- HUB-001: Support portable ONNX inference packages.
- HUB-002: Support Safetensors weights where compatible.
- HUB-003: Preserve full training state separately, including optimizer/scheduler, scaler, epoch/step, RNG/sampler state when available, configuration, and metadata.
- HUB-004: Dataset packages include media, annotations, label maps, splits, manifest, and license.
- HUB-005: Validate integrity, trusted publisher signature, architecture, I/O, preprocessing, labels, compatibility, and legal license evidence before import. A valid signature does not itself approve a license.

## BD-ALPR pipeline
- ALPR-001: Implement 14 independent modules as specified in AI_MODULE_SPECIFICATIONS.md.
- ALPR-002: Expose inspectable per-stage evidence and calibrated confidence/quality, including provenance-linked visual evidence (normalized bounding boxes, polygons and keypoints) where the model produces it; unimplemented, skipped or failed stages must never display fabricated overlays.
- ALPR-003: Route uncertain, conflicting, unsupported, or poor-quality results to human review.
- ALPR-004: Preserve historical and non-standard Bangladesh plate formats as explicit validation cases.
- ALPR-005: Evaluate full-plate exact match and false auto-accept rate on leakage-controlled test data.
- ALPR-006: Final automatic acceptance must require an explicit, validated confidence-calibration flag; raw model scores alone must route to human review.

## Human review and learning
- LEARN-001: Human decisions: Approve, Correct, Reject, Need Review.
- LEARN-002: Predictions below the calibrated 95% threshold require approval; threshold is a policy target, not a claim of achieved accuracy.
- LEARN-003: Quality failures, disagreement, drift, or unsupported formats can require review regardless of score.
- LEARN-004: Only verified human corrections or trusted labels may enter supervised training.
- LEARN-005: Retraining requires independent evaluation, versioning, approval, deployment history, and rollback.

## Dashboard, API, data, security
- DASH-001: Provide the 16 dashboard pages listed in DASHBOARD_SPECIFICATION.md.
- API-001: Provide documented, authenticated, validated API groups.
- DB-001: Use PostgreSQL for structured application data; store large media and model artifacts in file/object storage.
- SEC-001: Enforce authentication, RBAC, secret handling, audit, integrity checks, resource limits, and safe package import.
- SEC-002: Never execute arbitrary imported model/dataset code without isolation and validation.

## Traceability
Track each requirement through implementation path, test case, test result, evidence, and status in REQUIREMENT_TRACEABILITY.md.

## Windows CI and verification
- WIN-CI-001: Run a Windows x64 source-verification workflow that executes the read-only acceptance-policy self-test, the repository test suite and Ruff, and uploads diagnostic evidence without modifying host security or service state.

- WIN-CI-002: Windows CI must retain a JUnit test report, Ruff JSON report and explicit exit-code summary in its always-uploaded diagnostics artifact, including when tests or lint fail.

- WIN-CI-003: Windows source verification must retain actionable diagnostics for assertion failures and native Qt test-process crashes, and must not proceed to packaging after a failed test run.

- WIN-CI-004: Windows CI must retain pytest and Ruff console output with Python faulthandler enabled, in addition to structured reports, so native Qt process aborts and assertion tracebacks remain diagnosable from uploaded artifacts.

## Current Windows CI evidence (2026-12-20)
- Run 50493951217 / artifact 17312291918 verifies the diagnostics workflow uploads logs, but reports pytest exit 3 (363 collected, two assertion failures and Qt fatal abort) and Ruff exit 1. WIN-CI-002/003/004 remain IN PROGRESS; this is not a passing source-verification run. Packaging remains gated.

- WIN-CI-005: Windows CI must run non-Qt tests and Qt GUI tests in separate processes, retain independent console/JUnit diagnostics and exit codes, and still fail the overall source-verification gate if either suite fails.

- ALPR-007: Mixed Bengali and ASCII digits within a plate's series or serial field must trigger human review and must never be auto-accepted.

## Windows test fixture integrity
- WIN-CI-006: Security validation tests for invalid publisher-key encodings must use representative invalid byte sequences, assert local rejection before network access, and not accidentally test an ASCII-escaped placeholder.

- WIN-CI-007: After successful dependency setup, Windows CI must run the isolated Qt suite and Ruff even if core pytest fails, retain their independent diagnostics, and combine all exit codes into the final failure gate. If dependency setup fails, these dependent checks may be skipped with the setup failure preserved.


## Windows CI diagnostics verification (2026-12-28)
- WIN-CI-008: After core pytest fails, CI must still execute isolated Qt tests and Ruff, preserve separate console/report evidence, and upload a diagnostics artifact even when the Qt process aborts. Workflow behavior must be verified from a real Windows runner artifact; source inspection alone is insufficient.
- Run 52114984475 / artifact 17977339560 verifies the independent steps and artifact upload. Core pytest, Qt and Ruff all failed; this requirement is verified as diagnostics behavior only, not source acceptance.


## Bounded video sampling
- INGEST-003: When the caller lowers `max_decoded_frames` without specifying `max_sampled_frames`, the sampler must automatically cap its default sample count to the decode budget. Explicit sample limits above the decode budget remain invalid.


## Windows host-family probe hardening (2026-12-30)
- WIN-ACC-002: The read-only Windows acceptance probe must require both a Windows 10/11 caption and Win32_OperatingSystem ProductType=1 (workstation), plus X64 process architecture. Windows Server/domain-controller product types must be rejected even if a test caption resembles a client OS. The probe must report ProductType and remain read-only. Native runner execution and actual Windows 10/11 client acceptance are required before marking TESTED.


## Windows acceptance self-test synchronization (2026-12-31)
- WIN-ACC-003: The Windows CI and Windows EXE/MSI release workflows must enforce the same expected self-test case count as `scripts/windows_acceptance_probe.ps1`; a mismatch must fail visibly rather than silently skipping acceptance policy. CI and release workflow count guards were corrected to 9 after the probe expanded to 9 cases. Native runner verification for this correction is pending.

- WIN-ACC-003 correction note (2026-12-31): CI self-test must compare the parsed case array count to 9, not merely update the failure message. Guard corrected in commit `3088276efd2db4f0257751d6d3dd6f6afc734928`; runner evidence pending.

## Windows lint verification
- WIN-CI-009: New or modified Python source files must satisfy the repository Ruff rules; changes to performance-oriented lint findings must preserve deterministic behavior and tie-breaking semantics.

## Temporal OCR regression coverage (2027-01-02)
- WIN-CI-010: Temporal OCR consensus must retain deterministic lexical tie-breaking when candidate vote counts are equal; regression coverage must verify the selected candidate and that disagreement still requires human review.
