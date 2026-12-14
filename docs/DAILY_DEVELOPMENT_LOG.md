# Daily Development Log

## 2026-12-14 — Phase 0.3 and 0.4 foundation work
- Inspected connected GitHub repository `monirwork111-droid/BD-ALPR`; default branch `main`; repository visibility verified PRIVATE.
- Added project overview, requirement register, traceability, roadmap, architecture, 14-module specification, dashboard specification, testing strategy, security policy, project state, daily log, and .gitignore.
- Added Python package skeleton and read-only OS/CPU/RAM environment inspection.
- Initial CI run `49183023176`: pytest `2 passed`; Ruff failed with SIM102. Corrected the finding.
- CI run `49183604502` for commit `9563e3fb55796de28da54f264ae33ec60ef368a4` completed successfully: package installation passed, pytest `2 passed`, Ruff `All checks passed!`.
- Phase 0.4: added `hardware.py` with read-only filesystem capacity and GPU candidate probes. Supported signals: NVIDIA via `nvidia-smi`, AMD via `rocm-smi`, Intel Linux PCI inventory via `lspci`, and Apple Silicon architecture candidate. No package, driver, or system setting changes are performed.
- Added unit tests for storage success/failure and GPU vendor/no-tool/probe-failure paths. These are mocked command-output tests, not physical hardware certification.
- Split ENV-001 into subrequirements ENV-001a..e; parent remains IN PROGRESS until runtime and platform matrix checks are complete.
- Latest Phase 0.4 CI run is pending at the time of this log update.
- No Ubuntu host or Google Drive integration has been inspected or configured.

## Next
1. Verify Phase 0.4 GitHub Actions result; fix any failures before proceeding.
2. Inspect the Ubuntu host using read-only diagnostics and capture OS/CPU/RAM/storage/GPU/network/ports.
3. Add platform-specific checks based on actual host facts; do not install drivers or services without approval.
4. Continue installer/runtime architecture after hardware facts are available.

## 2026-12-14 — Windows inventory hardening and prerequisites
- Verified run 49186771644 (run 60): 27 pytest tests passed and Ruff passed on both Windows Server 2022 and Windows Server 2025.
- Run 59 had 27 tests pass but failed Ruff due to import ordering in a test; moved imports to module scope and verified the correction in run 60.
- Hardened the fixed PowerShell CIM probe with shell=False, an 8-second timeout, and no ExecutionPolicy override.
- Added windows_prerequisites.py: read-only runtime/tool command discovery, selected service metadata, and TCP listening endpoint inventory.
- Added explicit-port conflict matching; the module does not invent application ports or modify services, firewall, or network settings.
- Added parser, malformed-data, singleton/list, port validation, conflict matching, non-Windows guard, timeout, and shell-free invocation tests.
- Run 49186868651 passed: 36/36 tests and Ruff passed on both Windows Server 2022 and 2025. ENV-001g and ENV-001h are marked TESTED for the mocked Windows inventory behavior.
- Native Windows 10/11 physical-host validation remains outstanding. Current CI uses Windows Server runners and mocked PowerShell/CIM responses.

## 2026-12-14 — Initial Windows desktop shell
- Added an optional PySide6 desktop dependency and the `bd-alpr` console entry point; also added `python -m bdalpr.desktop` launch support.
- Added the first resizable desktop window with Overview and navigation tabs for Live Recognition, Training, Human Review, Model & Dataset Hub, Diagnostics and Settings.
- Added a lightweight, read-only host health snapshot for OS, CPU, memory, architecture, environment and filesystem free space.
- Feature tabs explicitly state that their functionality is not implemented; no camera capture, AI inference, training or background service starts.
- Added tests for host health values, unavailable storage/package metadata, explicit non-readiness, and a clear error when the optional PySide6 dependency is missing.
- GitHub Actions run 49187213822 passed: 40/40 tests and Ruff passed on Windows Server 2022 and 2025.
- Added a dedicated PySide6 smoke job that installs the GUI dependency and creates/inspects the actual seven-tab window. Run 49187429346 passed 1/1 smoke test on both Windows Server 2022 and 2025.
- Standard source CI run 49187439702 passed 40 tests with one expected optional-GUI skip and Ruff on both Windows runners.
- The GUI smoke uses Windows Server CI images with Qt offscreen mode; native Windows 10/11 client acceptance remains pending.
- Added docs/WINDOWS_DESKTOP_SHELL.md and traceability entry DESKTOP-001. Requirement remains IN PROGRESS pending native Qt/window and lifecycle validation.

## 2026-12-14 — Persistent desktop settings and lifecycle logging
- Added user-scoped application directories for config, data, logs, cache, models, datasets and backups. Path discovery is side-effect free; directories are created only when needed.
- Added a versioned JSON settings store with strict schema validation, a 64 KiB size limit, rejection of unknown fields and invalid values, preservation of malformed/unsupported files, and atomic temporary-file replacement.
- Added functional Settings controls for system/light/dark theme and DEBUG/INFO/WARNING/ERROR log level; startup loads persisted preferences and safely falls back to defaults without overwriting invalid settings.
- Added bounded UTF-8 rotating logs (5 MiB per file, three backups) and startup, shutdown and window-close lifecycle events.
- Added tests for settings defaults, round-trip persistence, atomic replacement, malformed/oversized/unknown/unsupported values, and the Qt settings interaction.
- GitHub Actions run 49192088500 passed 55 tests, 1 optional Qt skip and Ruff on each of Windows Server 2022 and 2025 runners.
- The same run's dedicated PySide6 smoke passed 1/1 on both runners, including Settings tab persistence and success feedback.
- Native Windows 10/11 client acceptance and non-blocking diagnostics UI integration remain outstanding.
- Next: connect read-only prerequisite inventory to a background diagnostics worker, then proceed to backend/data and backup/recovery foundations.

## 2026-12-14 — Non-blocking Windows diagnostics UI
- Added a lazy PySide6 QThread worker for the existing bounded, read-only Windows prerequisite inventory.
- Connected the Diagnostics tab to runtime/tool command discovery, selected service metadata and TCP listener display. The view shows up to 50 listeners and explicitly avoids claims of runtime compatibility or inferred port conflicts.
- The UI starts diagnostics only after an explicit user click; the probe uses the existing fixed PowerShell command, shell=False and an 8-second timeout. No service, firewall or network configuration is changed.
- Added controlled close handling: if diagnostics is active, window closure is deferred until the worker completes so a running QThread is not destroyed.
- GitHub Actions run 49192758915 passed 55 tests, 1 expected optional-GUI skip and Ruff on both Windows Server 2022 and 2025.
- The dedicated PySide6 smoke passed 1/1 on each runner, verifying settings persistence and background diagnostics results.
- Native Windows 10/11 client acceptance remains outstanding.
- Next: add explicit requirement-based diagnostic interpretation, then begin backend/data and backup/recovery foundations.

## 2026-12-14 — Optional FastAPI and PostgreSQL connectivity foundation
- Added optional backend dependencies (FastAPI, SQLAlchemy 2, psycopg 3 binary driver and Uvicorn) and the `bd-alpr-api` entry point.
- Added loopback-only local API health endpoints: liveness does not require a database; readiness checks a configured PostgreSQL connection with `SELECT 1` and returns 503 when unavailable.
- Database URL is read from `BDALPR_DATABASE_URL` only; URL validation accepts PostgreSQL/psycopg 3, hides passwords in safe representations, and does not write credentials to settings or logs.
- Added bounded SQLAlchemy pool settings and a 5-second PostgreSQL connection timeout. The API does not install PostgreSQL, create databases, run migrations or expose itself to the LAN.
- Added a disposable PostgreSQL 16 service integration job. Run 49193741543 passed the real psycopg 3 connection test (1/1).
- The same run passed 68 tests, 2 expected optional skips and Ruff on each Windows Server 2022/2025 runner; PySide6 GUI smoke passed 1/1 on both.
- Live PostgreSQL connectivity is verified; application models, migrations, managed media storage, backup/restore and Windows local PostgreSQL provisioning remain outstanding.
- Next: design the initial schema and Alembic migration set for immutable source assets, processing runs, stage evidence, review decisions and audit events.

## 2026-12-14 — Initial relational schema and Alembic migrations
- Added SQLAlchemy 2 models for source media metadata, processing runs, per-stage execution evidence, review decisions and audit events.
- Added database constraints for run/stage/review status values, non-negative sizes/durations, 0–1 confidence/quality, UUID keys and foreign-key lifecycle rules.
- Added Alembic revision `0001_initial_schema` and environment configuration that uses the process-provided PostgreSQL URL; tests may inject a SQLite connection without weakening production URL validation.
- Added migration upgrade/downgrade tests on SQLite and expanded PostgreSQL 16 CI integration to verify a real connection, schema upgrade, expected tables and downgrade.
- Run 49194644589 passed 73 tests, 2 expected skips and Ruff on Windows Server 2022/2025; Qt smoke passed 1/1 on both; PostgreSQL 16 migration integration passed.
- Alembic config now has an explicit path separator to avoid deprecation warnings in the latest re-run.
- Repository/service APIs, file storage, database provisioning, backup/restore and native Windows 10/11 acceptance remain outstanding.
- Next: implement repository/service APIs with transaction boundaries and validation, then managed filesystem storage with path containment and atomic writes.

## 2026-12-14 — Transaction-scoped repository layer
- Added repository functions for idempotent source asset registration, queued processing-run creation, per-stage evidence, human review decisions and append-oriented audit events.
- Repository functions flush pending changes but never commit; callers explicitly own commit/rollback boundaries.
- Asset metadata validation checks SHA-256 format, media type, size/dimensions/duration and canonical relative paths. Path validation rejects absolute paths, traversal, NUL/control characters, Windows reserved device names and trailing dots/spaces.
- Added repository tests for idempotency, duplicate hash/path conflicts, transaction rollback, path safety, stage metrics, human correction requirements and audit records.
- Run 49195395270 passed 94 tests, 2 optional skips and Ruff on Windows Server 2022/2025; PySide6 GUI smoke passed 1/1 on both; PostgreSQL 16 integration passed.
- The repository layer is not yet wrapped in transaction-owning services or production API routes. Actual file storage/path containment, backup/restore and native Windows 10/11 acceptance remain outstanding.
- Next: add a transaction-owning service layer and expose carefully validated local API routes, then build the managed filesystem asset store.

## 2026-12-14 — Transaction-owning backend service facade
- Added `create_session_factory` with autoflush disabled and `expire_on_commit=False`.
- Added typed BackendService operations that own SQLAlchemy commit/rollback boundaries for asset registration, processing-run creation, stage evidence, review decisions and audit events.
- BackendService rejects a session factory that expires ORM records on commit, avoiding detached-instance access failures.
- Added tests for successful commit, failed-operation rollback, and safe session-factory configuration.
- Extended the disposable PostgreSQL 16 integration test to execute a complete asset → run → stage → review → audit flow, verify all five tables, and downgrade the schema.
- Run 49196268807 passed 97 tests, 2 expected optional skips and Ruff on Windows Server 2022/2025; PySide6 GUI smoke passed 1/1 on both; PostgreSQL service integration passed.
- Production API routes/authentication, managed file storage, backup/restore and native Windows 10/11 acceptance remain outstanding.
- Next: design local API authentication, then expose validated service operations and implement safe filesystem asset storage.

## 2026-12-14 — Authenticated local workflow API and AssetStore
- Added environment-provisioned bearer authentication to all workflow write routes. Tokens must be at least 32 characters and are checked with a constant-time comparison; health endpoints remain unauthenticated.
- The local API refuses to start without `BDALPR_API_TOKEN` and binds to `127.0.0.1` only. Windows Credential Manager and per-user identity/RBAC are not implemented.
- Removed client-supplied audit actor identity; the current audit actor is the fixed `local-user` service identity. Review decisions and their audit event are committed atomically.
- Added a streaming AssetStore with SHA-256 calculation, a 2 GiB default size limit, relative path containment, symlink rejection, temporary-file fsync and atomic no-overwrite publication.
- Added AssetStore tests for streaming/readback, conflict/no-overwrite, size limits, empty/non-bytes input, path traversal and symlink escapes.
- Fixed FastAPI test database isolation with SQLite StaticPool and verified authenticated API routes on both Windows runners.
- Run 49198166372 passed 113 tests, 2 optional skips and Ruff on Windows Server 2022/2025; PySide6 GUI smoke passed 1/1 on both; PostgreSQL 16 integration passed.
- AssetStore is not yet joined transactionally with database metadata registration; no API file-upload route, orphan cleanup, retention or backup/restore exists yet.
- Next: integrate streamed file storage and metadata registration with cleanup/rollback, then add secure Windows token provisioning and per-user authorization.

## 2026-12-14 — Media ingestion saga and audit integrity
- Added `AssetIngestionService` to inspect file signatures (JPEG, PNG, GIF, WebP, AVI, MP4), stream source bytes through AssetStore, calculate SHA-256, and register metadata via BackendService.
- Asset registration and its `asset.registered` audit event are committed in the same database transaction. Re-registering the same hash/path is idempotent and does not append a duplicate registration event.
- On metadata transaction failure, ingestion uses hash-guarded file cleanup. If cleanup fails or the file hash changes, `AssetIngestionError` reports the orphan path/hash for manual reconciliation.
- Added tests for supported/unsupported signatures, successful metadata registration, cleanup after database conflict, orphan reporting after cleanup failure, and size-limit enforcement.
- Run 49199240440 passed 120 tests, 2 optional skips and Ruff on Windows Server 2022/2025; PySide6 smoke passed 1/1 on both; PostgreSQL 16 service/migration integration passed.
- The authenticated API still exposes metadata registration only; no streaming upload route or automated orphan reconciler exists.
- Next: expose AssetIngestionService through a size-limited authenticated streaming endpoint, then add an orphan reconciliation workflow.

## 2026-12-14 — Authenticated bounded raw-body upload API
- Exposed AssetIngestionService through `POST /api/v1/assets/upload?relative_path=...`; the endpoint accepts raw image/video bytes rather than multipart uploads.
- Enforced declared Content-Length (when present) and actual streamed byte count against the configured limit (2 GiB default); request data spools through an 8 MiB in-memory threshold and disk temporary file, while blocking file writes/ingestion run in the thread pool.
- The upload endpoint relies on signature detection and does not accept client-supplied MIME type or dimensions as verified metadata.
- If hash-guarded compensation cleanup fails, the API returns the orphan relative path, SHA-256 and size for manual reconciliation.
- Run 49199795441 passed 124 tests, 2 optional skips and Ruff on Windows Server 2022/2025; PySide6 GUI smoke passed 1/1 on both; PostgreSQL 16 integration passed.
- Remaining: automated orphan reconciliation, full decoder/malware validation, per-camera quotas, Windows Credential Manager and per-user authorization.

## 2026-12-14 — Read-only asset reconciliation
- Added AssetStore.scan() to inventory regular files, temporary partial writes, symlink/unsafe paths and scan errors without creating directories, following links or deleting data.
- Added BackendService.list_asset_metadata() returning immutable snapshots for reconciliation.
- Added AssetReconciliationService to report matching file/DB records, orphan files, missing files, SHA-256/size mismatches, temporary files, unsafe paths and scan errors.
- Authenticated GET /api/v1/assets/reconciliation exposes the bounded report. Reconciliation remains report-only; it does not mutate files or database records. Scheduled scans and approved cleanup do not exist yet.
- Run 49200301363 passed 128 tests, 2 optional skips and Ruff on Windows Server 2022/2025; PySide6 GUI smoke passed 1/1 on both; PostgreSQL 16 integration passed.
- Next: expose read-only reconciliation through an authenticated API/CLI and add explicit-approval cleanup with hash checks.

## Log template
### YYYY-MM-DD — Milestone
- Scope:
- Files changed:
- Tests executed:
- Results/evidence:
- Blockers:
- Next step:


## 2026-12-14 — Authenticated streaming upload API
- Added POST /api/v1/assets/upload as a bearer-protected raw request-body streaming endpoint. It checks Content-Length when present and enforces the actual streamed-byte limit, with an 8 MiB memory-to-disk spool threshold; disk writes run off the event loop.
- The endpoint invokes AssetIngestionService, which sniffs JPEG/PNG/GIF/WebP/AVI/MP4 signatures, streams and hashes the asset, registers database metadata and appends the asset audit event. Client MIME and dimensions are not trusted; dimensions/duration remain unset until trusted decoders are integrated.
- If database registration fails, the service attempts hash-guarded file cleanup. If cleanup fails or the hash changes, the API returns the orphan relative path, SHA-256 and size for manual reconciliation.
- GitHub Actions run 49199795441 (run 239) passed 124 tests, 2 optional skips and Ruff on Windows Server 2022/2025. PySide6 GUI smoke passed 1/1 on both runners; PostgreSQL 16 integration passed 1/1.
- Next: automated orphan reconciliation, trusted image/video decoding, retention and encrypted backup/restore.


## 2026-12-14 — Read-only asset reconciliation API
- Added symlink-aware AssetStore inventory and BackendService asset metadata snapshots.
- Added AssetReconciliationService to compare relative paths, SHA-256 and size, reporting matched, orphaned, missing, modified, temporary, unsafe and scan-error entries without modifying files or database rows.
- Added authenticated GET /api/v1/assets/reconciliation with bounded response detail limit (1–500); the full scan runs off the event loop.
- GitHub Actions run 49200600577 (run 247) passed 129 tests, 2 optional skips and Ruff on Windows Server 2022/2025; PostgreSQL 16 integration passed 1/1 and PySide6 GUI smoke passed 1/1 on each runner.
- Next: scheduled scans, explicit-approval hash-guarded cleanup, trusted image/video decoder validation, retention and encrypted backup/restore.

## 2026-12-14 — Desktop Live Recognition workflow

- Scope: connect the desktop media workflow to authenticated upload, dependency-aware pipeline execution and persisted run history.
- Files changed: `src/bdalpr/desktop/api_client.py`, `src/bdalpr/desktop/live_recognition.py`, `src/bdalpr/desktop/window.py`, `pyproject.toml`, `tests/test_desktop_api_client.py`, `tests/test_desktop_qt.py`, README and project/backend/desktop/roadmap/changelog documentation.
- Implemented a loopback-only HTTPX client. Source files are streamed in bounded 1 MiB chunks; upload, run creation, execute and detail retrieval are sequenced explicitly.
- Added a Qt page that performs network work on a QThread, shows saved runs and exposes all 14 stage results. Token input is session-only; blank input uses the same Windows Credential Manager token as the API or the process environment token.
- The UI does not claim to perform ALPR inference. Current handlers still produce the expected not_implemented/skipped states.
- Tests added/updated, but no successful CI execution or local test execution is available yet.
- Blocker: GitHub Actions jobs are failing before runner allocation; this is not evidence of source test failure or success.
- Next: inspect the first runner-backed CI result, correct any lint/test failures, then implement trusted media decoding and stage-artifact inspection.
