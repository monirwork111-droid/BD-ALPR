# Project State

**Project:** BD-ALPR Autonomous Learning AI  
**Active release target:** Windows 10/11 x64 EXE + MSI only  
**Current phase:** Prioritized Windows packaging and installer acceptance  
**Last reviewed:** 2026-12-14

## Immediate delivery priority
Complete the Windows desktop executable and both installer formats before resuming other product feature development. Package the currently implemented desktop shell honestly; do not present the shell as the completed ALPR product. The original requirements remain mandatory for the full product and will resume after the packaging milestone.

## Latest verified source and CI
- Latest source commit before packaging work: `e538dec2e2587d737687377ab80c03aaa8a4aa36`.
- Associated push workflow run 49203117005 (run 291) completed successfully: Windows Server 2022/2025 tests and lint, PySide6 desktop smoke on both Windows runners, and PostgreSQL integration. Retrieved metadata did not expose pytest totals; no artifacts were published.
- Previous detailed baseline: run 49202199836 (run 277), 145 pytest passed and 3 optional skips on each Windows runner, Ruff passed on each; GUI smoke passed 1/1 on both runners; PostgreSQL 16 integration passed 1/1.
- Packaging workflow and scripts are being introduced in the current development commit. No EXE/MSI build or install test has yet been verified in this project state.
- Existing CI evidence: https://github.com/monirwork111-droid/BD-ALPR/actions/runs/49203117005

## Implemented foundation
- Read-only Windows host inventory, CPU/memory/storage reporting, GPU candidate discovery and prerequisite/service/listener inventory.
- PySide6 seven-tab desktop shell with Overview, Live Recognition, Training, Human Review, Model & Dataset Hub, Diagnostics and Settings. Unimplemented product areas are explicitly labelled.
- User-scoped paths, validated settings persistence, rotating logs and background diagnostics worker.
- Optional FastAPI loopback API with bearer-protected workflow writes.
- PostgreSQL models, migrations, transaction-scoped repositories and transaction-owning services.
- Managed asset storage with bounded streaming, SHA-256, path/symlink safety, atomic publication, media signature checks, still-image validation, read-only reconciliation and explicit-approval hash-guarded cleanup.
- Windows CI on Windows Server 2022/2025 and PostgreSQL 16 integration.

## Packaging implementation added for the immediate milestone
- PyInstaller onedir build definition for a standalone desktop EXE with PySide6 runtime collection.
- Inno Setup 6 script for a per-machine x64 setup EXE, Program Files installation and shortcuts.
- WiX Toolset 4 MSI definition with x64 scope, stable UpgradeCode and major-upgrade behavior.
- Windows release workflow runs project tests/lint, builds the common payload once, smoke-tests startup, builds both installers, tests installation/launch/uninstallation and MSI repair, generates SHA-256 checksums and uploads artifacts.
- Local PowerShell packaging script and packaging documentation.
- These definitions are implementation work only until the GitHub workflow actually passes and artifacts are inspected.

## Not yet verified / outstanding for packaging
- Successful PyInstaller build with all Qt runtime plugins on Windows.
- Successful Inno Setup compilation and setup EXE installation/uninstallation.
- Successful WiX compilation and MSI install/repair/uninstall.
- Same-version payload equivalence and artifact checksum verification from a completed workflow run.
- Clean Windows 10 and Windows 11 x64 install/upgrade/repair/uninstall acceptance.
- Code signing with a valid project identity; no signing identity has been supplied.

## Full product requirements remain pending
The package is only the desktop shell. The following remain mandatory for the completed product:
- All 14 independent AI modules with inspectable outputs and metrics.
- Production dashboard and analytics.
- Training runtime, datasets, checkpoints and model evaluation.
- Human review and verified-correction workflow.
- Controlled learning, approval, model versioning and rollback.
- Model/dataset hub, backup, restore, retention and recovery.
- Production security, per-user identity/RBAC and native Windows 10/11 acceptance.

## Safety and release rules
- Never claim an installer is complete before a real build and install lifecycle test passes.
- Never mark a requirement TESTED without recorded evidence.
- Do not silently install services, drivers, firewall rules or database servers.
- Do not overwrite user data during upgrades or uninstall.
- Keep settings, logs, datasets, models and backups outside the application installation folder.
- Do not sign binaries without a valid authorized signing identity.

## Next actions
1. Run the Windows EXE/MSI packaging workflow and fix actual build/test failures.
2. Inspect uploaded artifacts and checksums.
3. Perform clean Windows 10 and Windows 11 x64 acceptance.
4. Only after installer acceptance, resume the remaining BD-ALPR application requirements.
