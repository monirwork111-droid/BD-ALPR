# BD-ALPR Autonomous Learning AI

BD-ALPR is an integrated AI platform for Bangladesh vehicle and license-plate recognition, designed around 14 independently measurable modules, inspectable evidence, human review and controlled learning.

## First delivery: Windows 10/11 x64
The active target is one integrated Windows application distributed as EXE and MSI. Both installers must install the same application and release. Linux, macOS, Docker/cloud and mobile targets are deferred until Windows delivery is complete and verified.

## Product principles
- Fourteen independently trainable and evaluated AI modules.
- Inspectable evidence, calibrated confidence and explicit uncertainty at every stage.
- Human approval for uncertain results; only verified corrections may enter supervised training.
- Versioned models, datasets, training state, audit history, rollback and recovery.
- Safe automation with approval for privileged or destructive changes.

## Project status
Latest associated push CI run 49203117005 (run 291) completed successfully: Windows Server 2022/2025 test and lint jobs, PySide6 GUI smoke on both runners, and PostgreSQL integration all passed. Retrieved job metadata did not expose pytest totals; the previous detailed baseline is run 49202199836 (145 passed, 3 optional skips on each Windows runner, GUI smoke 1/1 on each, PostgreSQL integration 1/1). Run 291 published no artifacts. The backend includes SQLAlchemy models, validated repositories, transaction-owning services, bearer-protected loopback workflow routes, bounded raw-body media upload, signature detection, hash-guarded ingestion rollback and authenticated read-only filesystem/database reconciliation endpoint for orphan, missing, mismatched and unsafe files. Scheduled reconciliation, explicit-approval orphan cleanup, full media decoding validation, Windows Credential Manager, per-user authorization, backup/restore, native Windows 10/11 acceptance, production AI features and EXE/MSI installers remain incomplete.

## Documentation
- [Windows release plan](docs/WINDOWS_RELEASE_PLAN.md)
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
- [Security](docs/SECURITY.md)
- [Changelog](CHANGELOG.md)
- [Daily development log](docs/DAILY_DEVELOPMENT_LOG.md)

## Important
Do not commit camera datasets, credentials, private keys, model checkpoints or database backups to this repository. Use controlled artifact storage and encrypted backups.
