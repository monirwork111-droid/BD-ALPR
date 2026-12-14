# Security and Data Protection

- Use least privilege, authentication, RBAC, and auditable administrative actions.
- Keep tokens, passwords, OAuth credentials, private keys, and production secrets out of Git.
- The optional backend reads its PostgreSQL URL from the process environment; never persist it in settings, source files or logs. Safe URL output must hide the password.
- Workflow API routes require a bearer token from `BDALPR_API_TOKEN` (minimum 32 characters); token comparison is constant-time. Never log, commit, or include the token in diagnostics. The current app does not yet provision it through Windows Credential Manager.
- Every local workflow write endpoint requires BDALPR_API_TOKEN as a Bearer token; it must be at least 32 characters and is compared in constant time. Keep it out of Git, settings files, logs and shell history. Token provisioning through Windows Credential Manager is not yet integrated.
- The API binds to 127.0.0.1 only. A shared local API token is not per-user authentication; current audit events use the service actor local-user. Implement per-user identity and RBAC before multi-user or LAN exposure.
- Production credential provisioning through Windows Credential Manager or another approved secret store is not implemented yet; do not use shell history or plaintext files for real database passwords.
- Validate file types, archive paths, sizes, hashes, manifests, model architecture, and dataset licenses. AssetStore enforces relative path rules, size limits, symlink rejection and atomic no-overwrite writes; its database ingestion integration remains outstanding.
- Do not execute arbitrary code embedded in imported model or dataset packages.
- Isolate untrusted conversion/training workloads and apply CPU, memory, disk, and time limits.
- Encrypt sensitive backups and restrict access to camera imagery and personal data.
- Define retention and deletion policies before collecting real-world plate data.
- Require explicit approval before privileged driver/system changes or production model deployment.
- Maintain backup/restore procedures and model rollback.
