# Project State

**Project:** BD-ALPR Autonomous Learning AI  
**Active release target:** Windows 10/11 x64 EXE + MSI only  
**Current phase:** Windows desktop, backend connectivity and initial schema foundation  
**Last reviewed:** 2026-12-14

## Delivery priority
Deliver one integrated Windows application through EXE and MSI. Both installers must install the same application version. Linux, macOS, Docker/cloud, web deployment and mobile targets are deferred until Windows release acceptance passes.

## Latest verified CI
- GitHub Actions run 49196268807 (run 168) passed the standard Windows test and lint jobs on Windows Server 2022 and 2025: 97 pytest tests passed, 2 optional tests skipped, and Ruff reported "All checks passed" on each runner.
- Dedicated PySide6 GUI smoke run 49196268807 passed 1/1 on both Windows Server 2022 and 2025.
- PostgreSQL 16 integration in run 49196268807 passed against a disposable service database using psycopg 3; it verified connection, schema upgrade/table creation/downgrade and transaction-owning service operations across all five core tables.
- Standard tests and PostgreSQL service integration: https://github.com/monirwork111-droid/BD-ALPR/actions/runs/49196268807

## Implemented foundation
- Read-only host profile detection for OS family, architecture and environment.
- Basic OS, CPU, logical CPU and best-effort memory reporting.
- Storage capacity reporting.
- GPU candidate discovery via nvidia-smi / rocm-smi and Linux lspci.
- New Windows CIM inventory: OS caption/version/build/architecture, CPU name/core counts, total visible memory, display adapter names and driver versions.
- Windows WMI AdapterRAM is explicitly labelled unreliable/unverified and is not reported as verified VRAM.
- Windows CIM display adapters are integrated into GPU candidate inventory.
- Mock-based tests for parser behavior, unavailable probes, GPU candidate conversion and safety.
- Read-only Windows prerequisite inventory added for runtime/tool executable presence, selected PostgreSQL/Redis/Docker/WSL/BD-ALPR service metadata, and TCP listeners. Port conflicts are computed only when an explicit required-port list is supplied; this implementation passed run 62 CI.
- Initial PySide6 desktop shell scaffold added with Overview, feature-navigation placeholders, read-only host health summary, refresh action and honest not-implemented states. PySide6 is optional; launch commands and current limits are documented in docs/WINDOWS_DESKTOP_SHELL.md.
- Added a dedicated Windows CI job that installs PySide6 and creates/inspects the real Qt window on Windows Server 2022 and 2025; baseline GUI smoke passed in run 85.
- User-scoped application data paths now separate config, data, logs, cache, models, datasets and backups without creating directories during path discovery.
- Versioned JSON settings support validated theme/log-level preferences, a 64 KiB input limit, rejection of unknown/invalid fields, preservation of invalid files, and atomic temporary-file replacement.
- The Settings tab now provides theme and log-level controls; startup loads saved preferences and uses safe defaults without overwriting invalid settings.
- Rotating UTF-8 logs are bounded to 5 MiB per file with three backup files; startup, shutdown and window-close lifecycle events are logged.
- Diagnostics tab runs the existing read-only Windows runtime/service/TCP listener inventory on a QThread worker, displays a bounded summary, and leaves the UI thread responsive. It performs no service, firewall or network changes.
- Optional FastAPI backend added with loopback-only API launch, liveness/readiness endpoints, environment-only PostgreSQL URL configuration and a bounded SQLAlchemy/psycopg connection probe.
- Initial SQLAlchemy models and Alembic migration now cover media asset metadata, processing runs, per-stage evidence, human review decisions and audit events.
- Transaction-scoped repository functions register assets idempotently, validate relative paths, create processing runs, record stage evidence/reviews and append audit events. Repositories flush but do not commit; the caller owns transaction boundaries.
- BackendService owns commit/rollback boundaries for core operations using expire_on_commit=False sessions; human review and its audit event are written atomically.
- FastAPI workflow routes and strict request schemas expose asset registration, processing-run creation, stage evidence, human review and audit-event append. Repository conflicts, missing records and invalid input map to explicit HTTP errors.
- Every workflow write route requires an environment-provisioned bearer token (minimum 32 characters, constant-time comparison); health endpoints remain read-only. Audit actor is currently the service identity local-user; per-user identity and RBAC are not implemented.
- Added AssetStore for bounded streaming writes, SHA-256 calculation, path containment, symlink rejection and atomic no-overwrite publication. It is not yet integrated with the asset API/database transaction or retention management.
- Run 168 verified the service workflow against PostgreSQL 16 and both Windows CI test suites. New API authentication/routes, atomic review audit and AssetStore tests are awaiting CI verification.
- Asset path validation rejects absolute paths, traversal, NUL/control characters, Windows reserved device names and ambiguous trailing dot/space segments.
- A transaction-owning BackendService facade now commits successful operations and rolls back failures; it requires a session factory configured with expire_on_commit=False.
- Run 168 standard CI passed 97 tests, 2 optional skips and Ruff on both Windows runners; dedicated GUI smoke passed 1/1 on both; PostgreSQL 16 integration verified the complete repository/service flow and migration rollback.
- Project requirements, architecture, traceability, security, dashboard and 14-module specifications.

## Current unverified changes
- Real Qt window creation is verified on Windows Server 2022/2025 CI runners, but clean native Windows 10 and Windows 11 client acceptance has not yet been performed.
- Native physical Windows 10/11 host inventory has not yet been manually validated; CI tests run on Windows Server 2022/2025 and use mocked PowerShell/CIM payloads.
- Executable discovery confirms only command presence/path; CUDA, ROCm, Intel and CPU inference framework compatibility remains unverified.
- Newly added authenticated workflow API and atomic AssetStore tests are pending CI; managed storage is not yet connected to database asset registration.

## Not implemented
- Full Windows runtime compatibility checks for CUDA, ROCm, Intel and CPU inference; executable presence alone is not runtime compatibility.
- Native Windows 10/11 validation of runtime/service/port inventory and real-world port ownership.
- Production dashboard, analytics and diagnostic interpretation. The Diagnostics tab currently displays observed inventory only; it does not certify runtime compatibility or infer required-port conflicts.
- Production API routes for asset/run/review workflows, authentication for local write operations, processing orchestration and managed media/model file storage. The service facade exists but is not yet exposed through API routes.
- Backup/restore and recovery workflows.
- Adaptive CPU/GPU inference and training runtime, job queue and checkpoints.
- Production implementations of all 14 independent AI modules.
- Dashboard, model/dataset hub, analytics, diagnostics, audit and human review.
- Controlled learning, verified-correction gate, independent evaluation, approval, model versioning and rollback.
- Windows EXE bootstrapper and MSI, offline install, prerequisites, upgrade/repair/uninstall.
- Clean Windows 10/11 x64 acceptance and release artifact verification.

## Next incomplete milestone
1. Design local API authentication and expose the transaction-owning services through validated loopback routes.
2. Add managed filesystem media/model storage with symlink-safe containment, content hashes, atomic no-overwrite writes and retention, then backup/restore preflight.
3. Perform native Windows 10/11 x64 acceptance for permissions, settings, logs and diagnostics.
4. Continue backend orchestration, adaptive inference and the 14 AI modules; build EXE/MSI after lifecycle and data safety are in place.

## Safety and verification
- Environment inspection is read-only by default.
- Ask before privileged driver/runtime installation, firewall/security changes, destructive operations, data overwrite/restore, external uploads, public exposure or billable resources.
- Back up before migrations and upgrades.
- Never execute arbitrary code from imported model/dataset packages.
- Never claim platform, GPU backend, module or release support until tested on the stated target.
- Never mark a requirement TESTED without a recorded passing result.
- Do not claim 95% accuracy from architecture alone; use calibrated metrics and human review.

## Development host limitation
The previously supplied host was Ubuntu 26.04.1 x86_64 under WSL2, i5-3427U (2 cores/4 threads), 1.8 GiB RAM and about 65 GB free on the backing Windows C: volume. It is suitable for lightweight coding/tests, not full model training or production multi-service deployment. Do not confuse it with the separately mentioned Ubuntu 24.04 VM/server.

## Deferred platforms
Linux, macOS, Docker/cloud, web deployment and mobile remain in long-term product architecture but are outside active implementation until Windows EXE/MSI acceptance criteria pass.
