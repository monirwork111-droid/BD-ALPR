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
Latest CI run 49193741543 passed: Windows Server 2022/2025 each passed 68 tests, 2 expected optional skips and Ruff; PySide6 GUI smoke passed 1/1 on each runner; PostgreSQL 16 integration passed 1/1 using psycopg 3. The desktop includes user-scoped data folders, validated atomic JSON preferences, theme/log-level controls, bounded rotating logs and non-blocking read-only Diagnostics. The optional local FastAPI service uses a loopback-only bind and environment-provided PostgreSQL connection. Native Windows 10/11 acceptance, schema migrations, production AI features and EXE/MSI installers remain incomplete.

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
