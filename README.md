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
The repository contains specifications and early read-only environment-detection foundations. The latest observed Windows CI run failed on a cross-platform container-marker test; a test fix has been committed, but corrected-head CI is pending. The Windows application, production AI pipeline, dashboard and EXE/MSI installers are not yet implemented. Architecture documents and package-format detection are not a working release.

## Documentation
- [Windows release plan](docs/WINDOWS_RELEASE_PLAN.md)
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
