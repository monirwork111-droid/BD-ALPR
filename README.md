# BD-ALPR Autonomous Learning AI

BD-ALPR is an integrated AI platform for Bangladesh vehicle and license-plate recognition, designed around 14 independently measurable modules, inspectable evidence, human review and controlled learning.

## Active release target
Windows 10/11 x64 EXE + MSI is the first packaging target. Linux, macOS, Docker/cloud and mobile packaging remain deferred, while shared business logic and contracts are kept platform-neutral.

## Product requirements
- Fourteen independently trainable and evaluated AI modules.
- Inspectable evidence, calibrated confidence and explicit uncertainty at every stage.
- Human approval for uncertain results; only verified corrections may enter supervised training.
- Versioned models, datasets, training state, audit history, rollback and recovery.
- Dashboard, live media ingestion, training, human review, model/dataset hub and analytics.
- Adaptive CPU/GPU compute with runtime verification and safe CPU fallback.
- Secure API, PostgreSQL metadata, managed media/model storage, backup and restore.

## Current implementation state
The repository now includes an independent Vehicle Detection model boundary and an optional ONNX Runtime YOLOX-style inference adapter. It verifies model manifest compatibility and weights SHA-256, preprocesses bounded RGB images with manifest-declared letterboxing, decodes explicitly declared objectness/class-score tensors, applies class-wise NMS, maps boxes back to normalized source-image coordinates, and supports CPU execution with CUDA-provider initialization/runtime fallback. Tests use a fake ONNX Runtime and synthetic tensors; no trained production weights or licensed Bangladesh dataset are bundled, no accuracy is claimed, and the default Vehicle Detection handler remains unregistered until a real licensed model package passes evaluation. The repository has environment diagnostics, a PySide6 desktop shell with an initial 14-module AI Pipeline monitor and View dialogs, settings/logging, an authenticated local workflow API, PostgreSQL models/services, managed asset storage with Pillow still-image verification, PyAV AVI/MP4 first-frame decoding deterministic bounded video frame sampling (one PyAV decoder thread and a 256 MiB cumulative encoded-frame budget by default), provenance-linked derived-frame asset persistence and authenticated video-sampling API and desktop frame-metadata and selected-frame preview workflow, a 14-stage dependency-aware orchestration framework with schema-v1 normalized-coordinate visual evidence, database-verified image-asset UUID/SHA-256 provenance, and a Live Recognition stage selector that fetches authenticated image content and renders overlays on a background worker (CI verification pending), dataset/model manifest validators, deterministic group-level dataset splits and a conservative Bangladesh plate-format validation handler backed by versioned 2022 Gazette area/class catalogues. It now also has transactional persistence for complete 14-stage reports, structured per-stage data/metrics, explicit not_implemented status, authenticated run-history/detail endpoints, and a Windows desktop Live Recognition workflow for authenticated media upload, pipeline execution and persisted run inspection. The validator routes reserved/unknown catalogues and unsupported formats to review; it does not prove BRTA registration or ownership. Missing AI model handlers report not_implemented; model ZIP import now requires a trusted Ed25519 publisher signature and rechecks it during registry lifecycle operations. Dataset archive import/export and model export remain pending. Version-scoped model license evidence submission, actual PDF/TXT/PNG/JPEG document upload (25 MiB limit), server-computed SHA-256 verification, authenticated evidence retrieval, independent reviewer decisions and an activation/rollback approval gate are implemented in source (CI pending). The workflow does not determine legal ownership or rights, and reviewer identity is not authenticated through per-user RBAC. An authenticated execution endpoint invokes the dependency-aware PipelineRunner and persists its complete results. Since trained detection/OCR handlers are not registered, current runs correctly report not_implemented/skipped states rather than performing image inference. The Model & Dataset Hub tab now accepts authenticated streaming ZIP model-package imports, safely extracts archives with traversal/symlink/size/compression-ratio checks, validates the manifest and declared artifact SHA-256 values, rejects undeclared package files, and installs verified versions into the immutable registry; the desktop UI performs import on a background worker. It also lists versions and supports confirmed activation/rollback. Import authenticates a trusted Ed25519 signing key, but does not approve legal licenses, activate a version, execute model code or load it into inference. The desktop workflow is an orchestration interface only: current default runs still report not_implemented/skipped because trained detection/OCR handlers are absent. The page requires the local API and configured PostgreSQL database. This is not a claim that AI models are implemented or trained.

The Windows EXE/MSI workflow run 49207416409 completed successfully on Windows Server 2022: 147 tests passed, 2 skipped, Ruff passed, both installer formats compiled and their install/launch/uninstall tests passed; MSI repair, checksum generation and artifact upload also passed. Artifact: [BD-ALPR-Windows-x64-0.1.0](https://github.com/monirwork111-droid/BD-ALPR/actions/runs/49207416409/artifacts/16715442296). Native Windows 10/11 clean-machine acceptance and separate upgrade tests remain pending. New pipeline, validator, hub, report-persistence, video-sampling, API, repository visual-provenance and desktop stage-overlay tests are still awaiting successful current-source CI execution; latest ONNX Vehicle Detection Windows CI/release attempts (49269703904/49269703916) failed with no job steps or retrievable logs; source tests and installer results remain unknown. Always check the linked workflows for their final evidence before treating a feature as tested.

## Documentation
- [Windows release plan](docs/WINDOWS_RELEASE_PLAN.md)
- [Windows packaging guide](docs/WINDOWS_PACKAGING.md)
- [Windows desktop shell](docs/WINDOWS_DESKTOP_SHELL.md)
- [Backend and PostgreSQL data layer](docs/BACKEND_DATA_LAYER.md)
- [Security and data protection](docs/SECURITY.md)
- [Managed asset storage](docs/ASSET_STORAGE.md)
- [Project state](docs/PROJECT_STATE.md)
- [Requirements](docs/REQUIREMENTS.md)
- [Requirement traceability](docs/REQUIREMENT_TRACEABILITY.md)
- [Roadmap](docs/ROADMAP.md)
- [Architecture](docs/ARCHITECTURE.md)
- [14 AI modules](docs/AI_MODULE_SPECIFICATIONS.md)
- [Model and dataset license review](docs/MODEL_DATASET_LICENSE_REVIEW.md)
- [Vehicle Detection ONNX Runtime contract](docs/VEHICLE_DETECTION_ONNX_CONTRACT.md)
- [Model package verification](docs/MODEL_PACKAGE_VERIFICATION.md)
- [Model registry and rollback](docs/MODEL_REGISTRY.md)
- [Bangladesh plate format rules](docs/BANGLADESH_PLATE_RULES.md)
- [Dashboard specification](docs/DASHBOARD_SPECIFICATION.md)
- [Testing strategy](docs/TESTING.md)
- [All-in-one automation requirements](docs/ALL_IN_ONE_AUTOMATION_REQUIREMENTS.md)
- [Platform-specific architecture](docs/PLATFORM_SPECIFIC_ARCHITECTURE.md)
- [Changelog](CHANGELOG.md)
- [Daily development log](docs/DAILY_DEVELOPMENT_LOG.md)

## Data safety
Do not commit camera datasets, credentials, private keys, model checkpoints or database backups. Use controlled artifact storage and encrypted backups.
