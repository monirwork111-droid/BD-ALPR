# Backend and PostgreSQL Data Layer

## Current scope

The backend foundation provides an optional local FastAPI service, PostgreSQL connection configuration, a bounded readiness probe, SQLAlchemy models, an initial Alembic migration, transaction-owning services and initial workflow API routes. Managed media ingestion and backup/restore are not implemented yet.

## Install and launch

Install the optional backend dependencies in a development environment:

```powershell
python -m pip install -e ".[backend]"
```

The `bd-alpr-api` entry point starts the API on `127.0.0.1:8765` only. It does not bind to a LAN interface. It refuses to start unless `BDALPR_API_TOKEN` contains at least 32 characters. The API documentation endpoints are disabled.

- `GET /health/live`: process liveness; does not require a database.
- `GET /health/ready`: checks configured PostgreSQL connectivity using `SELECT 1`; returns HTTP 503 when the database is not configured or unavailable.

All `/api/v1/*` workflow endpoints require an `Authorization: Bearer <token>` header. The token is read from `BDALPR_API_TOKEN`, must be at least 32 characters, and is compared using a constant-time check. Health endpoints remain unauthenticated for local liveness/readiness checks. Missing token configuration fails closed with HTTP 503; missing/invalid bearer tokens receive HTTP 401.

Generate a development token with `bdalpr.backend.auth.generate_api_token()`. Provision it through a secure environment mechanism; the API does not write it to settings or logs. Windows Credential Manager integration and persistent secret provisioning are not implemented yet. The current token authenticates the local application process, not individual human users. Review records currently use a fixed `local-user` audit actor; per-user identity and authorization remain future work.

## Database connection

The backend reads `BDALPR_DATABASE_URL` from the process environment. PostgreSQL with the psycopg 3 driver is required. A plain `postgresql://` URL is normalized to `postgresql+psycopg://`.

Example shape only (do not commit real credentials):

```text
postgresql+psycopg://<user>:<password>@127.0.0.1:5432/bdalpr
```

The URL is not written to settings or logs. Its password is hidden in the safe diagnostic representation. Production credential provisioning through Windows Credential Manager or another approved secret store is not implemented yet; do not place real credentials in Git, documentation, or shell history.

Engine policy currently uses:
- Connection pre-ping.
- Pool size 5 and maximum overflow 5.
- Pool wait timeout 5 seconds.
- Connection recycle after 30 minutes.
- PostgreSQL connection timeout 5 seconds.

## Initial relational schema

The initial revision `0001_initial_schema` creates these tables:

- `media_assets`: source-media metadata, SHA-256, relative storage reference, MIME type, byte size and optional dimensions/duration. The source binary is not stored in PostgreSQL.
- `processing_runs`: end-to-end pipeline attempt, status, pipeline version and timestamps.
- `stage_executions`: per-module execution status, input/output references, model version, confidence, quality, duration, warnings and error details.
- `review_decisions`: reviewer decision, optional corrected plate and comment.
- `audit_events`: actor, action, target and JSON details.

Confidence and quality are constrained to the 0–1 range; sizes and durations are non-negative; status/decision values are constrained. UUID identifiers and JSON fields are used for portability across the test and PostgreSQL environments.

Apply the schema only after PostgreSQL is configured:

```powershell
alembic upgrade head
```

A downgrade to `base` removes the application tables and is destructive. It is used only by disposable CI integration tests; do not run it against production data. The desktop/API does not automatically create a database or apply migrations at startup.

Run 49194644589 passed the initial migration upgrade, table verification and downgrade against PostgreSQL 16. The same migration is tested against an in-memory SQLite database for fast developer tests.

## Transaction-scoped repositories

`bdalpr.backend.repositories` exposes validated operations for:

- Registering source assets by SHA-256 and canonical relative path. Re-registering the same hash/path is idempotent; conflicting hash/path assignments are rejected.
- Creating queued processing runs against an existing asset.
- Recording per-stage status, model version, input/output references, confidence, quality, duration, warnings and error metadata.
- Recording human review decisions; a `correct` decision requires a corrected plate.
- Appending audit events. No update/delete repository operation is provided for audit records.

Repository functions flush pending changes but never commit. The caller owns the SQLAlchemy transaction and must commit or roll back it. Asset paths reject absolute paths, traversal, NUL/control characters, Windows reserved device names and ambiguous trailing dots/spaces.

## Transaction-owning service facade

`bdalpr.backend.services.BackendService` wraps repository operations in a SQLAlchemy transaction. Successful calls commit; exceptions roll back. Construct it with `create_session_factory(engine)`, which sets `expire_on_commit=False` so returned ORM records remain readable after the transaction closes. The service rejects a default expiring session factory.

The PostgreSQL 16 integration test now creates an asset, processing run, stage record, review decision and audit event through the service facade, verifies all five tables, then downgrades the disposable database. Run 49196268807 passed this end-to-end database service check.

## Transaction-owning service layer and API routes

`bdalpr.backend.services.BackendService` wraps each repository operation in its own SQLAlchemy transaction. A successful call commits; an exception rolls back. It requires the application session factory configured with `expire_on_commit=False`. The service methods currently cover asset registration, processing-run creation, stage evidence, human review and append-only audit events.

The local FastAPI app exposes these initial JSON routes:

- `POST /api/v1/assets`: register validated source-asset metadata.
- `POST /api/v1/runs`: create a queued processing run for an existing asset.
- `POST /api/v1/runs/{run_id}/stages`: record one independently inspectable stage result.
- `POST /api/v1/runs/{run_id}/reviews`: record a human review decision.
- `POST /api/v1/audit-events`: append an audit event.

Request schemas reject unknown fields and enforce bounds before service calls. Repository errors map to HTTP 409 for asset conflicts, 404 for missing records and 422 for invalid repository input. Database configuration absence fails closed with HTTP 503. API tests use an isolated SQLite database; PostgreSQL CI separately verifies the service transaction workflow against PostgreSQL 16.

All write routes require Authorization: Bearer <token>. The token is read from BDALPR_API_TOKEN and must be at least 32 characters; comparisons use constant-time comparison. Health routes are read-only and do not require the token. The current bearer token is a local service credential, not individual user authentication: review reviewer_id remains supplied as review metadata, while audit actor identity is recorded as local-user. RBAC, per-user identity, pagination/query routes, processing orchestration and API rate limiting remain outstanding.

## Safety and current limitations

- The API starts only when explicitly launched; the desktop application does not auto-start it.
- The service binds to loopback only. Write routes require the environment-provisioned bearer token. Do not change this to a public/LAN bind without user authentication, authorization, TLS and an explicit security review.
- bd-alpr-api refuses to start if BDALPR_API_TOKEN is missing or shorter than 32 characters. bdalpr.backend.auth.generate_api_token() can create a high-entropy token; secure provisioning through Windows Credential Manager is not yet integrated.
- The service does not create databases, install PostgreSQL, create Windows services, run migrations or modify firewall rules.
- Readiness proves only that a configured database answers `SELECT 1`; it does not prove that the application schema is migrated or usable.
- Windows CI validates URL policy, engine options and health behavior. Run 49193741543 also passed a dedicated PostgreSQL 16 service integration test (1/1) using the real psycopg 3 driver and `SELECT 1`.
- The PostgreSQL integration job is infrastructure testing only; it does not make Linux a supported application delivery target.
- PostgreSQL 16 CI verifies connectivity and the initial schema upgrade/downgrade. It does not verify full processing workflows, concurrency behavior, backups, recovery or production database provisioning.
- Audit events are append-oriented by application design; database-level immutability enforcement is not implemented.
- bdalpr.storage.AssetStore now supports bounded streaming writes (2 GiB default limit), SHA-256 calculation, normalized relative paths, root/parent symlink rejection, same-directory temporary files, fsync and atomic no-overwrite publication. Read paths are checked for symlink/path escape. These storage tests are awaiting CI verification.
- AssetStore is not yet integrated with an upload endpoint or the database asset-registration transaction; orphan reconciliation, content-type verification, retention and model/dataset storage remain outstanding.
- Initial service operations are exposed through authenticated local API routes. The routes are not a complete production API and do not yet orchestrate the ALPR pipeline.

## Next data-layer work

1. Verify authenticated API routes and AssetStore tests in Windows CI; integrate streaming ingestion with database registration and orphan reconciliation.
2. Add managed model/dataset storage, content-type verification and retention policy.
3. Implement encrypted backup/restore with preflight validation and explicit approval before overwrite.
4. Decide and test the Windows local PostgreSQL provisioning and lifecycle model before packaging it in EXE/MSI.
