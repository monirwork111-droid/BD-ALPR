# Backend, API, PostgreSQL and Asset Storage

## Current scope

The Windows-targeted application now has an optional loopback FastAPI workflow API, a PostgreSQL connection layer, five initial relational tables, transaction-owning services, authenticated write routes, managed AssetStore and a bounded streaming upload endpoint. Filesystem/database work is coordinated through a compensating ingestion saga, not a shared atomic transaction.

## Install and launch

Install optional backend dependencies (including Pillow and PyAV for media decoding) in a development environment:

```powershell
python -m pip install -e ".[backend]"
```

The `bd-alpr-api` entry point binds to `127.0.0.1:8765` only. It refuses to start unless `BDALPR_API_TOKEN` contains at least 32 characters. API documentation endpoints are disabled.

Health endpoints:
- `GET /health/live`: process liveness; does not require a database or token.
- `GET /health/ready`: checks configured PostgreSQL connectivity using `SELECT 1`; returns HTTP 503 when the database is not configured or unavailable.

Workflow endpoints:
- `POST /api/v1/assets`: register validated source-asset metadata (not the binary file).
- `POST /api/v1/assets/upload?relative_path=...`: accept a raw image/video request body, enforce the configured size limit while streaming, verify still-image decoding or AVI/MP4 container plus first-frame decoding, store the binary and register decoder-derived metadata.\n- `POST /api/v1/assets/{asset_id}/sample-frames`: for an authenticated, registered AVI/MP4 asset, decode bounded frames using configurable stride/decode/sample limits and persist sampled PNGs as derived media assets with source/frame/timestamp/hash metadata and the sampling parameters/source-video hash; returns derived asset IDs and paths.\n- `GET /api/v1/assets/{asset_id}/content`: stream a registered image asset only after verifying its on-disk SHA-256 and size match database metadata; intended for authenticated desktop evidence preview.
- `POST /api/v1/runs`: create a queued processing run for an existing asset.
- `POST /api/v1/runs/{run_id}/stages`: record one independently inspectable stage result, including structured data and metrics.
- `POST /api/v1/runs/{run_id}/execute`: execute the registered PipelineRunner stages for the run's source asset, then persist the complete report. Unregistered AI modules remain explicitly not_implemented and downstream stages are skipped.
- `POST /api/v1/runs/{run_id}/report`: atomically persist a complete ordered 14-stage terminal report and finalize its run status. Duplicate reports and incomplete stage sets are rejected.
- `GET /api/v1/runs?limit=50`: list recent processing runs with source-asset metadata; limit is bounded from 1 to 500.
- `GET /api/v1/runs/{run_id}`: retrieve the source asset, run status/timestamps and every stage's references, model version, confidence, quality, duration, warnings, errors, structured data and metrics.
- `POST /api/v1/runs/{run_id}/reviews`: record a human review decision and its audit event atomically.
- `POST /api/v1/audit-events`: append an audit event.
- `GET /api/v1/assets/reconciliation?limit=100`: compare stored files and database metadata; read-only and does not delete or modify data.
- `POST /api/v1/assets/reconciliation/cleanup`: explicitly approved, hash-guarded orphan deletion with approval/completion/failure audit events.

All `/api/v1/*` routes require an `Authorization: Bearer <token>` header. The token is read from `BDALPR_API_TOKEN`, must be at least 32 characters, and is compared using a constant-time check. Missing token configuration fails closed with HTTP 503; missing or invalid bearer tokens receive HTTP 401. The upload endpoint checks both `Content-Length` (when present) and the actual streamed byte count against `max_upload_bytes` (2 GiB by default). It spools through an 8 MiB in-memory threshold to a temporary file, then invokes the ingestion saga off the event loop. Client-supplied MIME type and dimensions are not accepted as verified metadata.

The API resolves `BDALPR_API_TOKEN` when configured; otherwise on Windows it creates/reuses a token in the current user's Windows Credential Manager. The desktop client reads the same current-user credential when its optional session-only token field is blank; a pasted token is never written to settings or logs. On non-Windows hosts without an environment token, write routes fail closed. The token authenticates the local application process, not individual human users. Audit records currently use a fixed `local-user` actor; per-user identity and authorization remain future work.

## Database connection

The backend reads `BDALPR_DATABASE_URL` from the process environment. PostgreSQL with the psycopg 3 driver is required. A plain `postgresql://` URL is normalized to `postgresql+psycopg://`.

Example shape only (do not commit real credentials):

```text
postgresql+psycopg://<user>:<password>@127.0.0.1:5432/bdalpr
```

The URL is not written to settings or logs; its password is hidden in safe diagnostic representations. Windows Credential Manager is the Windows fallback; non-Windows deployments must provision `BDALPR_API_TOKEN` through an approved secret store. Do not place real credentials in Git, documentation or shell history.

Engine policy:
- Connection pre-ping.
- Pool size 5 and maximum overflow 5.
- Pool wait timeout 5 seconds.
- Connection recycle after 30 minutes.
- PostgreSQL connection timeout 5 seconds.

The API checks connectivity before workflow operations. It does not create databases, install PostgreSQL, create Windows services, run migrations or modify firewall rules. Readiness proves only that a configured database answers `SELECT 1`; it does not prove the application schema is migrated or usable.

## Initial relational schema

Alembic revision `0001_initial_schema` creates five tables; revision `0002_pipeline_report_payloads` adds durable per-stage `data_json` and `metrics_json` fields and allows explicit `not_implemented` run/stage states.

- `media_assets`: source-media metadata, SHA-256, relative storage reference, MIME type, byte size and optional dimensions/duration. Binary content is not stored in PostgreSQL.
- `processing_runs`: end-to-end pipeline attempt, status, pipeline version and timestamps.
- `stage_executions`: per-module execution status, input/output references, model version, confidence, quality, duration, warnings, error details, structured output data and numeric/string metrics.
- `review_decisions`: reviewer decision, optional corrected plate and comment.
- `audit_events`: actor, action, target and JSON details.

Confidence and quality are constrained to the 0–1 range; sizes and durations are non-negative; status and decision values are constrained. UUID identifiers and JSON fields are used.

Apply the schema only after PostgreSQL is configured:

```powershell
alembic upgrade head
```

A downgrade to `base` removes the application tables and is destructive. It is used only by disposable CI integration tests; do not run it against production data. The desktop/API does not automatically create a database or apply migrations at startup.

## Repositories and transaction-owning services

`bdalpr.backend.repositories` provides validated operations for:
- Idempotent source-asset metadata registration by SHA-256 and canonical relative path.
- Processing-run creation against an existing asset.
- Per-stage execution evidence with confidence, quality, model version, references, duration, warnings, errors, structured data and metrics.
- Complete 14-stage report persistence with run finalization and an audit event in one database transaction; read-only run history/detail queries.
- Human review decisions; a `correct` decision requires a corrected plate.
- Append-oriented audit events.

Repository functions flush but never commit. The caller owns the SQLAlchemy transaction.

`bdalpr.backend.services.BackendService` wraps operations in transactions. Successful calls commit; exceptions roll back. It uses `create_session_factory(engine)`, which sets `expire_on_commit=False` so returned ORM records remain readable after the transaction closes. Review decisions and their audit event are committed atomically.

## Managed AssetStore

`bdalpr.storage.AssetStore` is a standalone filesystem component:
- Streams bytes in bounded chunks and computes SHA-256 while writing.
- Defaults to a 2 GiB maximum per asset; callers can set a lower limit.
- Normalizes relative paths and rejects absolute paths, traversal, NUL/control characters, Windows reserved device names and ambiguous trailing dot/space segments.
- Rejects symlink roots, parent directories and file targets; checks resolved paths remain under the configured root.
- Writes to a same-directory temporary file, flushes and fsyncs it, then publishes with atomic no-overwrite hard-link creation. It fails closed if the filesystem cannot provide this operation.
- Provides checked read access; no general overwrite/delete API is exposed. A narrow `remove_if_matches` operation deletes only when the current file hash matches the expected value.

The service-level `AssetIngestionService` connects AssetStore with BackendService metadata registration. It sniffs JPEG/PNG/GIF/WebP/AVI/MP4 signatures; Pillow fully verifies still images and PyAV validates AVI/MP4 containers and decodes the first video frame. It then streams and hashes the source file and commits metadata plus the `asset.registered` audit event. On database failure it attempts hash-guarded file cleanup; if cleanup fails or the file hash changed, it raises `AssetIngestionError`. The upload API returns the orphan's relative path, SHA-256 and size so it can be reconciled. The authenticated `POST /api/v1/assets/upload` route exposes this saga; `POST /api/v1/assets` remains metadata-only. Automated orphan reconciliation, full decoder validation, retention and model/dataset storage remain outstanding.

## Read-only asset reconciliation

`AssetStore.scan()` produces a read-only inventory of regular files, temporary `.part` files, symlink/unsafe paths and scan errors. It does not create a missing root, follow symlinks, delete files or mutate database state.

`AssetReconciliationService.reconcile()` compares the inventory with `BackendService.list_asset_metadata()` and reports:
- Matching file/database records.
- Orphan files with no database metadata.
- Database records whose files are missing.
- SHA-256 or size mismatches.
- Temporary files, unsafe paths and scan errors.

The authenticated `GET /api/v1/assets/{asset_id}/content` endpoint streams registered image bytes only after a fresh on-disk hash and size check; it is used by the desktop frame preview. The authenticated `GET /api/v1/assets/reconciliation?limit=100` endpoint exposes the report; `limit` is bounded from 1 to 500. Deletion is separate: `POST /api/v1/assets/reconciliation/cleanup` requires `approved: true`, a reason, a currently unregistered relative path and the expected SHA-256. It rechecks the file hash, records approval before deletion and records completion/failure afterward. No scheduled or automatic deletion is performed. A process-wide lock serializes registration and cleanup in the single local API process; multi-process API hosting is not supported.

## Verification evidence

GitHub Actions run 49200301363 passed:
- Windows Server 2022 and 2025: 128 tests passed, 2 optional tests skipped, Ruff passed on each runner.
- PySide6 desktop smoke: 1/1 passed on each Windows runner.
- PostgreSQL 16 integration: connection, schema upgrade/table verification/downgrade and service-level asset/run/stage/review/audit transactions passed.
- API bearer-token allow/deny, bounded raw-body upload, signature detection, no client-supplied dimensions, AssetStore path/write safety, ingestion compensation/orphan reporting and read-only reconciliation tests passed.

Workflow: https://github.com/monirwork111-droid/BD-ALPR/actions/runs/49200301363

## Remaining limitations and next work

- The API is loopback-only and bearer-token protected, but it is not a complete production API: per-user identity, RBAC and rate limiting remain outstanding. Run history has bounded limit pagination; cursor pagination and filters remain future work.
- The execute endpoint invokes the dependency-aware PipelineRunner and persists its results. The desktop Live Recognition page now uploads selected image/video files, creates and executes a run, and displays persisted history and stage details. The page uses a background QThread and a loopback-only API client. Because trained detection/OCR handlers are not registered, default runs still return not_implemented/skipped states; the UI does not claim plate recognition or camera capture.
- The API token can be provisioned through the environment or Windows Credential Manager. Per-user identity and RBAC remain outstanding.
- Service-level file/database ingestion uses a compensating saga, not a truly atomic cross-resource transaction. Automated orphan reconciliation and full decoder validation are not implemented.
- Database-level audit immutability, backup/restore, retention, recovery and production database provisioning are outstanding.
- Native Windows 10/11 acceptance has not been performed; CI runs on Windows Server 2022/2025.
- PostgreSQL CI is infrastructure testing only; it does not make Linux a supported application delivery target.

Next:
1. Add scheduled reconciliation, trusted image/video decoder validation and per-camera quotas; explicit-approval cleanup is implemented.
2. Design per-user identity/authorization, RBAC and rate limiting; Windows Credential Manager token fallback is implemented.
3. Add managed model/dataset storage, retention and encrypted backup/restore with preflight checks.
4. Decide and test the Windows local PostgreSQL provisioning/lifecycle model before packaging it in EXE/MSI.


## Pipeline report persistence milestone (new; CI pending)

Migration `0002_pipeline_report_payloads` adds JSON fields for stage `data` and `metrics`, and expands database status constraints to represent `not_implemented` explicitly. The repository validates a report contains exactly 14 unique, ordered stage indices (0–13), valid terminal statuses, bounded confidence/quality/duration/references and finite JSON payloads no larger than 512 KiB per stage. Reports are persisted with run finalization and a `pipeline.report_persisted` audit event in one transaction; duplicate or already-finalized reports are rejected.

The authenticated API now exposes:
- `POST /api/v1/runs/{run_id}/report`
- `GET /api/v1/runs?limit=...`
- `GET /api/v1/runs/{run_id}`

Run details return the full stage payload, including warnings, error, data and metrics. This is persistence/query infrastructure only: the API does not yet invoke PipelineRunner, perform image inference, or make the desktop Live Recognition page operational. New migration/service/API tests have been committed; no successful CI run has yet executed them.
