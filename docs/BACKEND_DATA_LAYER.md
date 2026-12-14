# Backend and PostgreSQL Data Layer

## Current scope

The backend foundation provides an optional local FastAPI service, PostgreSQL connection configuration, a bounded readiness probe, SQLAlchemy models and an initial Alembic migration. Repository/service workflows, media ingestion and backup/restore are not implemented yet.

## Install and launch

Install the optional backend dependencies in a development environment:

```powershell
python -m pip install -e ".[backend]"
```

The `bd-alpr-api` entry point starts the API on `127.0.0.1:8765` only. It does not bind to a LAN interface. The API documentation endpoints are disabled in this initial local service.

- `GET /health/live`: process liveness; does not require a database.
- `GET /health/ready`: checks configured PostgreSQL connectivity using `SELECT 1`; returns HTTP 503 when the database is not configured or unavailable.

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

## Safety and current limitations

- The API starts only when explicitly launched; the desktop application does not auto-start it.
- The service binds to loopback only. Do not change this to a public/LAN bind without authentication, authorization, TLS and an explicit security review.
- The service does not create databases, install PostgreSQL, create Windows services, run migrations or modify firewall rules.
- Readiness proves only that a configured database answers `SELECT 1`; it does not prove that the application schema is migrated or usable.
- Windows CI validates URL policy, engine options and health behavior. Run 49193741543 also passed a dedicated PostgreSQL 16 service integration test (1/1) using the real psycopg 3 driver and `SELECT 1`.
- The PostgreSQL integration job is infrastructure testing only; it does not make Linux a supported application delivery target.
- PostgreSQL 16 CI verifies connectivity and the initial schema upgrade/downgrade. It does not verify full processing workflows, concurrency behavior, backups, recovery or production database provisioning.
- Audit events are append-oriented by application design; database-level immutability enforcement is not implemented.
- Media asset paths are stored as relative references, but the path-containment/file-write service is not implemented yet.

## Next data-layer work

1. Add repository/service APIs for asset registration, processing-run lifecycle, stage evidence, review decisions and append-oriented audit events.
2. Add managed filesystem storage with path containment, content hashes, atomic writes and retention policy.
3. Implement encrypted backup/restore with preflight validation and explicit approval before overwrite.
4. Decide and test the Windows local PostgreSQL provisioning and lifecycle model before packaging it in EXE/MSI.
