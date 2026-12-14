# Security and Data Protection

- Use least privilege, authentication, RBAC and auditable administrative actions.
- Keep tokens, passwords, OAuth credentials, private keys and production secrets out of Git.
- The backend reads its PostgreSQL URL from `BDALPR_DATABASE_URL`; never persist it in settings, source files or logs. Safe URL output must hide the password.
- Every workflow API write route requires a bearer token from `BDALPR_API_TOKEN` (minimum 32 characters), checked with a constant-time comparison. The API refuses to start without it and binds to `127.0.0.1` only.
- Never log, commit, or include API/database credentials in diagnostics. Windows Credential Manager provisioning is not implemented; do not use shell history or plaintext files for real production secrets.
- The current bearer token authenticates the local application process, not an individual human. Audit events currently use the fixed service actor `local-user`. Implement per-user identity and RBAC before multi-user or LAN exposure.
- AssetStore validates relative paths, rejects traversal and symlink escapes, enforces size limits, and publishes files atomically without overwriting existing targets. It fails closed if the filesystem cannot provide atomic no-overwrite publication.
- AssetStore is not yet integrated with database metadata registration; implement rollback cleanup and orphan reconciliation before production ingestion.
- Validate file types, archive paths, sizes, hashes, manifests, model architecture and dataset licenses.
- Do not execute arbitrary code embedded in imported model or dataset packages.
- Isolate untrusted conversion/training workloads and apply CPU, memory, disk and time limits.
- Encrypt sensitive backups and restrict access to camera imagery and personal data.
- Define retention and deletion policies before collecting real-world plate data.
- Require explicit approval before privileged driver/system changes or production model deployment.
- Maintain backup/restore procedures and model rollback.
