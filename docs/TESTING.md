# Testing Strategy

- Unit tests for each module, schema, parser, validator, and utility.
- Contract tests between pipeline stages and API boundaries.
- Integration tests for database, storage, job queue, model registry, and dashboard/backend.
- End-to-end tests using synthetic fixtures first, then licensed representative plate images/video.
- Installer tests in clean supported OS environments, including offline path where supported.
- Security tests for authentication, RBAC, path traversal, malicious package/import handling, secrets, and resource limits.
- Recovery tests for interrupted jobs, checkpoints, database restore, artifact integrity, and rollback.
- Performance tests across CPU/GPU profiles and representative input sizes.

Record command, environment, dataset/version, expected result, actual result, timestamp, and evidence. Do not mark TESTED without a passing recorded result.
