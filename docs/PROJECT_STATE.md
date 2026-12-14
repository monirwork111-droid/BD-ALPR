# Project State

**Project:** BD-ALPR Autonomous Learning AI  
**Active release target:** Windows 10/11 x64 EXE + MSI only  
**Current phase:** Windows desktop, authenticated backend API and managed-storage foundation  
**Last reviewed:** 2026-12-14

## Delivery priority
Deliver one integrated Windows application through EXE and MSI. Both installers must install the same application version. Linux, macOS, Docker/cloud, web deployment and mobile targets are deferred until Windows release acceptance passes.

## Latest verified CI
- GitHub Actions run 49202199836 (run 277) passed standard Windows test and lint jobs on Windows Server 2022 and 2025: 145 pytest tests passed, 3 optional tests skipped, and Ruff reported "All checks passed" on each runner.
- Dedicated PySide6 GUI smoke passed 1/1 on both Windows Server 2022 and 2025.
- PostgreSQL 16 integration passed using psycopg 3; it verifies connection, schema upgrade/table creation/downgrade and service-level asset/run/stage/review/audit transactions.
- Run 277 verifies bearer-protected raw-body upload, size enforcement, media signature detection, authenticated read-only reconciliation, explicit-approval orphan cleanup, audited deletion, Windows Credential Manager token resolution and fail-closed behavior.
- CI evidence: https://github.com/monirwork111-droid/BD-ALPR/actions/runs/49202199836

## Implemented foundation
- Read-only host profile detection for OS family, architecture and environment.
- Basic OS, CPU, logical CPU and best-effort memory reporting; storage capacity reporting.
- GPU candidate discovery via nvidia-smi / rocm-smi and Linux lspci.
- Windows CIM inventory: OS caption/version/build/architecture, CPU name/core counts, total visible memory, display adapter names and driver versions.
- Windows WMI AdapterRAM is explicitly labelled unreliable/unverified and is not reported as verified VRAM.
- Read-only Windows prerequisite inventory for runtime/tool executable presence, selected PostgreSQL/Redis/Docker/WSL/BD-ALPR service metadata and TCP listeners. Port conflicts are computed only when an explicit required-port list is supplied.
- PySide6 desktop shell with Overview, Settings and Diagnostics plus honest placeholders for unimplemented product features. Settings include validated theme/log-level preferences and atomic JSON persistence.
- User-scoped application paths for config, data, logs, cache, models, datasets and backups.
- Rotating UTF-8 logs bounded to 5 MiB per file with three backup files; startup, shutdown and window-close lifecycle events are logged.
- Diagnostics tab runs read-only Windows inventory on a QThread worker and keeps the UI responsive. No service, firewall or network changes are made.
- Dedicated PySide6 GUI smoke creates and inspects the real seven-tab window on Windows Server 2022/2025 CI runners.
- Optional FastAPI local API binds only to 127.0.0.1:8765. Health endpoints expose liveness/readiness.
- Workflow write routes support metadata registration, bounded raw-body media upload, processing-run creation, per-stage evidence, human review and audit-event append.
- The authenticated upload route checks Content-Length when present and the actual streamed byte count, spools with an 8 MiB memory threshold, and runs signature detection/ingestion off the event loop. Client-supplied MIME type and dimensions are not treated as verified metadata.
- Every workflow write route requires an environment-provisioned bearer token of at least 32 characters, compared in constant time. The API refuses to start without a valid token; health endpoints remain unauthenticated.
- Audit events use a fixed `local-user` actor. The token authenticates the local application process, not an individual human; per-user identity and RBAC are not implemented.
- PostgreSQL connection configuration is read from `BDALPR_DATABASE_URL`; credentials are not written to settings or logs. The API checks database connectivity before workflow operations.
- SQLAlchemy models and Alembic revision `0001_initial_schema` define media assets, processing runs, stage executions, review decisions and audit events.
- Transaction-scoped repository functions validate asset metadata/paths and create processing, stage, review and audit records. Repository functions flush but do not commit.
- BackendService owns commit/rollback boundaries; review decisions and their audit event are written atomically.
- PostgreSQL 16 CI verifies schema upgrade, table creation, service transactions and downgrade on a disposable database.
- AssetStore supports bounded streaming writes, SHA-256 calculation, path containment, symlink rejection, no-overwrite atomic publication, safe reads, hash-guarded removal and read-only filesystem inventory.
- AssetIngestionService detects JPEG/PNG/GIF/WebP/AVI/MP4 signatures, streams/hash-stores source media, registers metadata through BackendService and commits an asset audit event in the database transaction.
- On database registration failure, ingestion attempts hash-guarded file cleanup; if cleanup fails or the hash changes, the API returns the orphan path/hash/size for manual reconciliation.
- AssetReconciliationService compares file hashes/paths with database metadata and reports matching, orphaned, missing, mismatched, temporary and unsafe entries without deleting or changing anything.
- Authenticated `GET /api/v1/assets/reconciliation` exposes the read-only report with a bounded result limit (1–500); it does not perform cleanup.
- Asset paths reject absolute paths, traversal, NUL/control characters, Windows reserved device names and ambiguous trailing dot/space segments.
- Requirements, architecture, requirement traceability, security, dashboard and 14-module AI specifications are documented.

## Current unverified changes and limitations
- Native Windows 10/11 client acceptance has not been performed. GUI and standard CI use Windows Server 2022/2025 runners.
- Native physical Windows 10/11 hardware inventory has not been manually validated; CIM tests use mocked payloads.
- CUDA, ROCm, Intel and CPU inference framework compatibility remains unverified. Executable discovery confirms only command presence/path.
- Authenticated GET reconciliation is read-only. A separate POST cleanup route requires `approved: true`, a reason, a rechecked unregistered path and matching SHA-256; it writes approval/completion/failure audit events. It never runs automatically.
- Full decoder validation and AssetStore integration with model/dataset lifecycle, retention and backup/restore are outstanding.
- API bearer tokens resolve from `BDALPR_API_TOKEN` or Windows Credential Manager. Per-user identity/RBAC remain outstanding.

## Not implemented
- Scheduled orphan scans, trusted image/video decoder validation, per-camera quotas and model/dataset retention.
- Windows Credential Manager integration, per-user authentication/authorization, RBAC, rate limiting and full read/query API endpoints.
- Backup/restore, retention and recovery workflows.
- Local PostgreSQL provisioning/lifecycle management for Windows.
- Production dashboard, analytics and diagnostic interpretation.
- Adaptive CPU/GPU inference, training runtime, job queue, checkpoints and model evaluation.
- Production implementations of all 14 independent AI modules.
- Model/dataset hub, controlled learning, verified-correction gate, independent evaluation, approval, model versioning and rollback.
- Windows EXE bootstrapper and MSI, offline install, prerequisites, upgrade/repair/uninstall.
- Clean Windows 10/11 x64 acceptance and release artifact verification.

## Next incomplete milestone
1. Add scheduled orphan scans, trusted image/video decoder validation and per-camera quotas; explicit-approval cleanup is implemented and audited.
2. Design per-user identity/authorization, RBAC and rate limiting; local token provisioning through Windows Credential Manager is implemented.
3. Implement backup/restore, retention and recovery with preflight validation and explicit approval before overwrite.
4. Perform native Windows 10/11 x64 acceptance for permissions, settings, logs, diagnostics and API lifecycle.
5. Continue backend orchestration, adaptive inference and the 14 AI modules; build EXE/MSI only after lifecycle and data safety are in place.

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
