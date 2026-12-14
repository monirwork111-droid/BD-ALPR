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
Latest standard Windows CI run 49192758915 passed on Windows Server 2022 and 2025: 55 tests, one expected optional-GUI skip and Ruff passed on each runner. The desktop includes user-scoped data folders, validated atomic JSON preferences, theme/log-level controls, bounded rotating logs and a non-blocking read-only Diagnostics tab. Dedicated PySide6 GUI smoke passed 1/1 on both runners. Native Windows 10/11 acceptance, production AI features and EXE/MSI installers remain incomplete.

## Documentation
- [Windows release plan](docs/WINDOWS_RELEASE_PLAN.md)
- [Windows desktop shell](docs/WINDOWS_DESKTOP_SHELL.md)
- [Backend and PostgreSQL data layer](docs/BACKEND_DATA_LAYER.md)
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
