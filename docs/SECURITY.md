# Security and Data Protection

- Use least privilege, authentication, RBAC and auditable administrative actions.
- Keep tokens, passwords, OAuth credentials, private keys and production secrets out of Git.
- The backend reads its PostgreSQL URL from `BDALPR_DATABASE_URL`; never persist it in settings, source files or logs. Safe URL output must hide the password.
- Every workflow API write route requires a bearer token from `BDALPR_API_TOKEN` (minimum 32 characters), checked with a constant-time comparison. The API refuses to start without it and binds to `127.0.0.1` only.
- Never log, commit, or include API/database credentials in diagnostics. Windows Credential Manager provisioning is not implemented; do not use shell history or plaintext files for real production secrets.
- The current bearer token authenticates the local application process, not an individual human. Audit events currently use the fixed service actor `local-user`. Implement per-user identity and RBAC before multi-user or LAN exposure.
- AssetStore validates relative paths, rejects traversal and symlink escapes, enforces size limits, and publishes files atomically without overwriting existing targets. It fails closed if the filesystem cannot provide atomic no-overwrite publication.
- AssetIngestionService coordinates AssetStore with database metadata registration using hash-guarded compensating cleanup. The authenticated raw-body upload route enforces Content-Length and actual streamed-byte limits, sniffs JPEG/PNG/GIF/WebP/AVI/MP4 signatures, and does not trust client MIME or dimensions. If cleanup cannot safely remove a file, the API returns its relative path, SHA-256 and size for manual reconciliation. Automated orphan reconciliation and full decoder validation remain outstanding.
- Validate file types, archive paths, sizes, hashes, manifests, model architecture and dataset licenses.
- Do not execute arbitrary code embedded in imported model or dataset packages.
- Isolate untrusted conversion/training workloads and apply CPU, memory, disk and time limits.
- Encrypt sensitive backups and restrict access to camera imagery and personal data.
- Define retention and deletion policies before collecting real-world plate data.
- Require explicit approval before privileged driver/system changes or production model deployment.
- Maintain backup/restore procedures and model rollback.

- Run 49199795441 passed authenticated upload authorization, size enforcement, media-signature and orphan-reporting tests on Windows Server 2022 and 2025. Native Windows 10/11 acceptance remains pending.
