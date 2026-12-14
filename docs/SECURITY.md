# Security and Data Protection

- Use least privilege, authentication, RBAC, and auditable administrative actions.
- Keep tokens, passwords, OAuth credentials, private keys, and production secrets out of Git.
- The optional backend reads its PostgreSQL URL from the process environment; never persist it in settings, source files or logs. Safe URL output must hide the password.
- Production credential provisioning through Windows Credential Manager or another approved secret store is not implemented yet; do not use shell history or plaintext files for real database passwords.
- Validate file types, archive paths, sizes, hashes, manifests, model architecture, and dataset licenses.
- Do not execute arbitrary code embedded in imported model or dataset packages.
- Isolate untrusted conversion/training workloads and apply CPU, memory, disk, and time limits.
- Encrypt sensitive backups and restrict access to camera imagery and personal data.
- Define retention and deletion policies before collecting real-world plate data.
- Require explicit approval before privileged driver/system changes or production model deployment.
- Maintain backup/restore procedures and model rollback.
