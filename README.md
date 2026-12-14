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
The repository has environment diagnostics, a PySide6 desktop shell, settings/logging, an authenticated local workflow API, PostgreSQL models/services, managed asset storage and an initial 14-stage dependency-aware orchestration framework. The pipeline framework reports missing model handlers as not_implemented; it is not a claim that AI models are implemented or trained.

The Windows EXE/MSI build workflow is under verification. Tests/lint, PyInstaller payload build and startup smoke passed in release run 49207416409; Inno Setup compilation was still running at the last check and MSI/lifecycle/artifact verification remained pending. The new pipeline commits have queued Windows CI runs. Always check the linked workflows for their final evidence before treating a feature as tested.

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
- [Dashboard specification](docs/DASHBOARD_SPECIFICATION.md)
- [Testing strategy](docs/TESTING.md)
- [All-in-one automation requirements](docs/ALL_IN_ONE_AUTOMATION_REQUIREMENTS.md)
- [Platform-specific architecture](docs/PLATFORM_SPECIFIC_ARCHITECTURE.md)
- [Changelog](CHANGELOG.md)
- [Daily development log](docs/DAILY_DEVELOPMENT_LOG.md)

## Data safety
Do not commit camera datasets, credentials, private keys, model checkpoints or database backups. Use controlled artifact storage and encrypted backups.
