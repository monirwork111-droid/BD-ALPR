# BD-ALPR Autonomous Learning AI

BD-ALPR is an integrated AI platform for Bangladesh vehicle and license-plate recognition, designed around 14 independently measurable modules, inspectable evidence, human review and controlled learning.

## First delivery: Windows 10/11 x64
The immediate milestone is to package the currently implemented PySide6 desktop shell as a standalone executable and provide both EXE setup and MSI installers. Both installers must consume the same application payload and version. Linux, macOS, Docker/cloud and mobile targets are deferred.

## Product principles
- Fourteen independently trainable and evaluated AI modules.
- Inspectable evidence, calibrated confidence and explicit uncertainty at every stage.
- Human approval for uncertain results; only verified corrections may enter supervised training.
- Versioned models, datasets, training state, audit history, rollback and recovery.
- Safe automation with approval for privileged or destructive changes.

## Project status
The existing foundation includes Windows host diagnostics, a seven-tab PySide6 shell, local settings/logging, a loopback authenticated workflow API, PostgreSQL models/services and managed asset storage. The shell explicitly identifies recognition, training, human review and model/dataset hub as not yet implemented. The EXE/MSI packaging definitions and Windows release workflow are now authored, including PyInstaller, Inno Setup, WiX, startup/install lifecycle checks and SHA-256 artifact generation. No packaging workflow run or installer artifact has yet been verified. Native Windows 10/11 clean-machine acceptance and code signing are outstanding. Packaging this shell is not completion of the 14-module AI product; the original requirements remain mandatory after the installer milestone.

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
- [Changelog](CHANGELOG.md)
- [Daily development log](docs/DAILY_DEVELOPMENT_LOG.md)

## Important
Do not commit camera datasets, credentials, private keys, model checkpoints or database backups to this repository. Use controlled artifact storage and encrypted backups.
