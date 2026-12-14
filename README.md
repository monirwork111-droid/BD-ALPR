# BD-ALPR Autonomous Learning AI

A universal, cross-platform AI development platform whose first application is Bangladesh vehicle and license-plate recognition (BD-ALPR).

## Project principles
- Fourteen independently trainable and evaluated AI modules.
- Inspectable evidence, calibrated confidence, and explicit uncertainty at every pipeline stage.
- Human approval for uncertain results; only verified corrections may enter supervised training.
- Versioned models, datasets, training state, audit history, rollback, and recovery.
- Cross-platform installation and adaptive CPU/GPU execution, subject to verified hardware support.

## Project status
The repository is in **Phase 0 — Foundation**. Scope and architecture are documented; application implementation, server setup, model training, and automated test results are not yet verified.

## Documentation
- [Project state](docs/PROJECT_STATE.md)
- [Requirements](docs/REQUIREMENTS.md)
- [Requirement traceability](docs/REQUIREMENT_TRACEABILITY.md)
- [Roadmap](docs/ROADMAP.md)
- [Architecture](docs/ARCHITECTURE.md)
- [14 AI modules](docs/AI_MODULE_SPECIFICATIONS.md)
- [Dashboard specification](docs/DASHBOARD_SPECIFICATION.md)
- [Testing strategy](docs/TESTING.md)
- [Security](docs/SECURITY.md)
- [Daily development log](docs/DAILY_DEVELOPMENT_LOG.md)

## Important
Do not commit real camera datasets, credentials, private keys, model checkpoints, or database backups to this repository. Use controlled artifact storage and encrypted backups.
