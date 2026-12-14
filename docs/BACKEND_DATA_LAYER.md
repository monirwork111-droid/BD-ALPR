# Backend and PostgreSQL Data Layer

## Current scope

The first backend slice provides an optional local FastAPI service, PostgreSQL connection configuration and a bounded readiness probe. It is a foundation only: no application tables, migrations, media ingestion or backup workflow are implemented yet.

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

## Safety and current limitations

- The API starts only when explicitly launched; the desktop application does not auto-start it.
- The service binds to loopback only. Do not change this to a public/LAN bind without authentication, authorization, TLS and an explicit security review.
- The service does not create databases, install PostgreSQL, create Windows services, run migrations or modify firewall rules.
- Readiness proves only that a configured database answers `SELECT 1`; it does not prove that the application schema is migrated or usable.
- Windows CI validates URL policy, engine options and health behavior. Run 49193741543 also passed a dedicated PostgreSQL 16 service integration test (1/1) using the real psycopg 3 driver and `SELECT 1`.
- The PostgreSQL integration job is infrastructure testing only; it does not make Linux a supported application delivery target.
- The live test certifies basic connectivity only. It does not verify application schema, migrations, transaction workflows, backups or production database provisioning.

## Next data-layer work

1. Add SQLAlchemy metadata and versioned Alembic migrations for immutable source assets, processing runs, per-stage evidence, review decisions and audit events.
2. Add a real PostgreSQL integration test job and verify migration/rollback behavior against the supported PostgreSQL version.
3. Add managed filesystem storage with path containment, content hashes, atomic writes and retention policy.
4. Implement encrypted backup/restore with preflight validation and explicit approval before overwrite.
5. Decide and test the Windows local PostgreSQL provisioning and lifecycle model before packaging it in EXE/MSI.
