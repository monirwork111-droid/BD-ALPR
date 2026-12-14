# All-in-One Autonomous Software Requirements

**Project:** BD-ALPR Autonomous Learning AI  
**Decision:** The product must be delivered as one integrated, user-facing software application. Internal components may be modular services or processes, but users should not need to install, configure, or operate separate products for normal workflows.

## 1. Product experience

The application must provide one consistent interface for:
- First-run setup, installation, updates, diagnostics, and recovery.
- OS, CPU, RAM, storage, GPU, driver, and runtime inspection.
- Adaptive compute configuration and resource monitoring.
- Camera/video/image ingestion and the complete 14-stage BD-ALPR pipeline.
- Stage-by-stage visual evidence, confidence/quality metrics, warnings, and processing history.
- Human review, correction, and approval.
- Dataset creation, annotation import, validation, splitting, and versioning.
- Independent training, evaluation, checkpointing, model comparison, deployment, and rollback for each AI module.
- Model and dataset import/export through the Universal Model/Dataset Hub.
- Analytics, audit logs, user/role management, settings, backup, restore, and help.

A unified dashboard/navigation and shared identity, settings, job queue, notifications, logs, and audit trail are required. Avoid duplicate screens or disconnected workflows.

## 2. Automation policy

Automate routine, reversible, low-risk operations by default:
- Detect the host environment and recommend or select a compatible execution profile.
- Check prerequisites, dependencies, storage, ports, services, database connectivity, and application health.
- Install or update application-managed dependencies after the user enables the relevant installation mode.
- Create required application directories, initialize/migrate the database, run self-tests, and report exact results.
- Select CPU/GPU inference backend only after runtime compatibility is actually verified; otherwise use a safe supported fallback.
- Schedule and queue jobs, monitor resources, checkpoint long-running training, recover interrupted jobs where possible, and notify the user.
- Back up application data/configuration/models according to a visible retention policy; verify backup integrity and support guided restore.
- Detect failures, collect diagnostics, suggest safe remediation, and retry only when retry is safe and bounded.
- Keep project state, requirement traceability, test evidence, and release notes current.

Never silently perform high-impact or privileged actions. Ask for explicit approval before:
- Installing or changing system-level GPU drivers, kernel modules, firewall/network rules, or OS security settings.
- Deleting, overwriting, or migrating user data; restoring a backup over live data.
- Uploading private images, datasets, logs, or model artifacts to a cloud service.
- Starting paid cloud compute or any billable external service.
- Deploying a model that changes automatic plate decisions in production.
- Enabling external access, changing credentials, or granting permissions.

Provide dry-run/preview, clear impact, rollback/recovery plan, and audit record for sensitive actions.

## 3. One application, modular internals

The user-facing product is one application, but implementation must remain modular:
- A desktop shell and unified web dashboard experience.
- A local application backend/API and background job supervisor.
- A pluggable inference/training runtime.
- A database and managed file/object storage.
- Optional remote worker agents for cloud or separate compute hosts.

These are implementation components, not separate products the user must manually orchestrate. A single-node installation should work without requiring Kubernetes or a multi-server deployment. Remote workers and cloud execution are optional extensions.

## 4. Installation and deployment

Provide one guided installer/onboarding flow per supported platform, with online and offline installation paths where feasible:
- Windows: signed installer (EXE/MSI).
- Linux: supported package/AppImage or guided installer.
- macOS: signed/notarized package where release infrastructure permits.
- Cloud/VPS: Docker-based deployment and guided remote-worker setup.

The installer must detect OS/architecture and hardware, check compatibility, show required disk space and permissions, install only application-managed components, initialize storage/database, run self-tests, and produce an installation report. Do not claim one binary can natively install on every OS. Driver setup and privileged OS changes require user/admin consent.

## 5. Unified AI workflow

All 14 AI modules remain independently trainable and versioned while being orchestrated in one pipeline:
1. Vehicle detection
2. Vehicle tracking
3. Plate detection
4. Plate corner detection
5. Plate rectification
6. Image quality assessment
7. Image enhancement
8. Character detection
9. Bangla OCR
10. Digit OCR
11. OCR fusion
12. Bangladesh plate validation
13. Temporal recognition
14. Final decision engine

Each stage must expose its own status, input/output evidence, model/version, processing time, confidence or task-specific quality metrics, and error/warning details. A failed or uncertain upstream stage must never be represented as a successful downstream result.

## 6. Human control and safe autonomous learning

- Preserve original media and a complete trace of predictions, model versions, corrections, approvals, and decisions.
- Raw model confidence is not calibrated probability.
- The 95% auto-accept target is a policy threshold only after calibration and validation; it is not a guaranteed accuracy claim.
- Route uncertain, low-quality, conflicting, unsupported, or drift-affected cases to human review.
- Only verified human corrections or trusted labels may enter supervised training datasets.
- Never use unverified predictions as ground truth.
- Retraining, evaluation, model promotion, and production deployment must be separate auditable steps; production promotion requires configured approval.
- Support rollback to a previously approved model.

## 7. Unified status and observability

A single system-status center must show:
- Installation and environment readiness.
- CPU/RAM/GPU/VRAM/storage usage and detected compatibility.
- API, database, storage, worker, camera/ingestion, and pipeline health.
- Active/queued/failed jobs and training progress.
- Backup freshness and restore-test status.
- Model versions, validation results, drift alerts, and deployment state.
- Actionable errors, logs, audit history, and exportable diagnostic bundles.

## 8. Reliability, privacy, and security

- Authentication, RBAC, secret management, secure defaults, and auditable actions.
- Validate imported model/dataset packages, metadata, hashes, paths, and compatibility; never execute arbitrary imported code as part of import.
- Encrypt sensitive backups and cloud transfers; make external upload opt-in.
- Use bounded retries, health checks, crash recovery, checkpointing, database migrations, and documented restore procedures.
- Respect resource limits and keep the system responsive during training.
- Clearly distinguish detected, inferred, unsupported, and verified hardware/runtime capabilities.

## 9. Acceptance criteria

Do not mark this requirement complete until evidence demonstrates:
- A single guided installation and first-run flow on each claimed supported OS.
- One dashboard can operate the complete workflow without requiring separate user-managed applications.
- Environment scan, self-test, database/storage initialization, and diagnostic reporting work.
- All 14 pipeline stages expose inspectable outputs and explicit failure/uncertainty states.
- Training, review, dataset/model management, backup/restore, and audit are accessible from the same application.
- Privileged, destructive, billable, privacy-sensitive, and production-impacting actions request approval.
- Automated tests and real-host integration tests pass; supported platform/hardware claims are backed by recorded evidence.

## 10. Delivery strategy

Build incrementally without reducing the final scope:
1. Unified application architecture and navigation shell.
2. Installer/onboarding and environment diagnostics.
3. Backend, database, storage, job supervisor, and system status.
4. Pipeline orchestration and inspectable module contracts.
5. Training/review/dataset/model management.
6. Backup, recovery, security, and audit.
7. Real AI models and measured validation.
8. Cross-platform packaging, integration tests, and release hardening.

This is the product direction for all future architecture, roadmap, requirements, and implementation decisions.