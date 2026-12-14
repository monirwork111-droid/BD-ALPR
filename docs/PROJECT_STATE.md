# Project State

**Project:** BD-ALPR Autonomous Learning AI  
**Active release target:** Windows 10/11 x64 EXE + MSI  
**Current phase:** Windows installer verification + full-product implementation  
**Last reviewed:** 2026-12-14

## Latest source and CI
- Current main includes the WiX Toolset v5 packaging compatibility update and the initial inspectable 14-stage pipeline orchestration contracts.
- Windows release run 49207416409 (run 6) completed successfully on Windows Server 2022. Pytest: 147 passed, 2 skipped; Ruff passed; PyInstaller payload build and startup smoke passed; Inno Setup EXE compile/install/launch/uninstall passed; WiX v5 MSI compile/install/repair/launch/uninstall passed; installer output checks and SHA-256 generation passed; artifact upload passed. Artifact ID 16715442296 (395,810,534 bytes; ZIP digest sha256:99be1627556f92d2b309d386185636609b7b6401d69028132419d465b72fa971; expires 2027-01-13).
- The full pipeline/hub/UI changes have not yet received a successful CI run. Run 49208320849 recorded 159 passed, 2 skipped and 1 failed due to a test handler signature mismatch; that mismatch was fixed. Subsequent runs failed before runner allocation (runner_id=0, no steps/logs), so the corrected pipeline tests and later UI/API changes remain unverified.
- Do not infer test success from queued/in-progress jobs. Inspect their final conclusions and logs before updating status.

## Implemented foundation
- Read-only Windows host inventory, CPU/memory/storage reporting, GPU candidate discovery and prerequisite/service/listener inventory.
- PySide6 desktop shell with Overview, Live Recognition, Training, Human Review, Model & Dataset Hub, Diagnostics and Settings. Several product pages remain explicit placeholders.
- User-scoped paths, validated settings persistence, rotating logs and background diagnostics worker.
- Optional FastAPI loopback API with bearer-protected workflow writes.
- PostgreSQL models, migrations, transaction-scoped repositories and transaction-owning services.
- Managed asset storage with bounded streaming, SHA-256, path/symlink safety, atomic publication, media signature checks, ingestion/reconciliation and explicit-approval hash-guarded cleanup.
- Windows CI on Windows Server 2022/2025 and PostgreSQL 16 integration.
- Initial 14-stage registry and typed pipeline result contracts, including dependency validation, failure isolation, confidence/quality bounds, timing, structured stage output and explicit not_implemented states. An authenticated module-catalogue API and desktop AI Pipeline table with 14 View detail dialogs use the same registry. A rule-based Bangladesh plate-format validator is integrated as the first executable stage handler after OCR Fusion; it remains review-only until official area/class catalogues are configured. This is not 14 working AI models.
- Dataset/model manifest validation contracts, deterministic group-level split assignment, and bounded ZIP extraction with path/symlink/size/compression-ratio checks, expected SHA-256 verification and atomic publication. Signature verification, full package manifest loading, model compatibility checks at import, and export workflows remain pending.
- Conservative Bangladesh plate syntax parser based on Road Transport Rules 2022, Rule 36 and Schedules 6/7. The versioned catalogue contains all 72 official registration-area labels, 31 Bengali class symbols, explicit aliases and class-specific series bounds. Series 01–10, western digits, unknown areas/classes and historical/special layouts require review. It does not verify BRTA ownership or registration status.

## Windows packaging
- PyInstaller onedir application payload, Inno Setup EXE installer, WiX MSI definition, local PowerShell packaging script and release workflow are committed.
- WiX harvesting was moved to WiX Toolset v5 after the previous MSI attempt failed with WIX0005 under WiX v4.
- The latest release workflow has passed test/lint, standalone app build and startup smoke. Installer compilation and lifecycle verification remain pending.
- Windows Server 2022 CI has verified the same payload build path, EXE install/launch/uninstall, MSI install/repair/launch/uninstall, checksum generation and artifact upload. Separate two-version upgrade tests, clean Windows 10/11 acceptance and code signing remain outstanding.

## Full product requirements still outstanding
- Real independently trainable/evaluated models for all 14 ALPR stages, including model adapters, licensed representative datasets and measured metrics.
- Image/video/camera ingestion and end-to-end inference.
- Full 16-page dashboard and real-time operational analytics.
- Dataset annotation/import, leakage-controlled splits, training queues, checkpoints, evaluation and model comparison.
- Human review queue and verified-correction workflow; only trusted labels may enter training.
- Controlled learning, calibrated 95% approval policy, model promotion, history and rollback.
- Universal model/dataset hub, package validation, version registry and safe import/export.
- Adaptive compute/runtime verification for CPU/GPU backends.
- Per-user identity/RBAC, stronger secret lifecycle, audit, retention, encrypted backup/restore and recovery.
- Windows 10/11 native clean-machine acceptance; other platforms remain deferred until Windows-first product requirements are met.

## Safety and release rules
- Never claim an installer or feature is complete without successful tests and recorded evidence.
- A missing model handler is not_implemented; failed or uncertain upstream stages must block downstream execution.
- Never train on unverified predictions or silently alter source media.
- Never delete user data during upgrade/uninstall or perform privileged/destructive actions without approval.
- Keep settings, logs, datasets, models and backups outside Program Files.
- Do not sign binaries without an authorized signing identity.

## Next implementation sequence
1. Finish and verify Windows EXE/MSI build and installer lifecycle; fix actual CI failures.
2. Integrate pipeline results with durable database/API evidence and the desktop Live Recognition page.
3. Implement safe image/video decoding and a first measurable image pipeline slice.
4. Implement independently versioned model adapters and training/evaluation lifecycle for each module.
5. Implement human review, trusted-label gating, dataset management and controlled learning.
6. Implement model/dataset hub, compute scheduler, backup/recovery, dashboard analytics and per-user RBAC.
7. Run complete end-to-end, security, performance and native Windows 10/11 acceptance; update traceability from evidence only.
