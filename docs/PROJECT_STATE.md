# Project State

**Project:** BD-ALPR Autonomous Learning AI  
**Repository:** https://github.com/monirwork111-droid/BD-ALPR  
**Current priority:** Windows 10/11 x64 EXE + MSI only  
**Current implementation phase:** Foundation; Windows app and installers are not yet implemented  
**Last reviewed:** 2026-12-14

## User-approved delivery priority
The user explicitly prioritized completing Windows EXE/MSI first because of limited conversation time. Linux, macOS, Docker/cloud, web deployment and mobile clients are deferred until the Windows release is complete. Preserve one integrated product and shared core; EXE and MSI are two distribution formats for the same release.

## Repository facts
- Private repository; default branch: main.
- Latest known commit before this scope update: 2b0d0d3cc15abf79277f9a4dfaf0b4989befd9d6.
- Baseline CI run 49183604502 passed package installation, 2 pytest tests and Ruff.
- Latest expanded tests/platform detection have been committed, but a passing CI result for the latest commit has not been verified.

## Implemented foundation (not a completed application)
- Read-only host profile detection for OS family, architecture, environment and installer-family hints.
- Read-only system profile probes for OS/release, CPU, logical CPUs, best-effort RAM, storage and GPU candidates.
- Mock-based unit tests have been added; latest passing status is unverified.
- Requirements, architecture, traceability, security, dashboard and AI module specifications are documented.

## Not implemented
- Windows desktop application shell and backend/service orchestration.
- Production database migrations and managed data/model storage.
- Full Windows hardware/runtime/service/port detection.
- Adaptive inference/training runtime.
- Production implementations of the 14 AI modules.
- Unified dashboard, training, datasets, human review and controlled learning.
- EXE bootstrapper, MSI, offline installer, upgrade/repair/uninstall.
- Clean Windows 10/11 installation and end-to-end acceptance tests.
- Production signing and distribution pipeline.

## Windows-only work sequence
1. Verify and stabilize Windows CI.
2. Implement read-only Windows environment probes.
3. Implement desktop shell and lifecycle.
4. Implement backend, data storage and safe migrations.
5. Implement AI runtime and 14-stage ALPR pipeline.
6. Implement dashboard and human-review/training workflows.
7. Package EXE/MSI with offline setup, upgrade, repair, rollback and uninstall.
8. Run clean Windows 10/11 x64 acceptance tests and publish verified artifacts.

See docs/WINDOWS_RELEASE_PLAN.md for acceptance criteria.

## Safety and verification rules
- Environment inspection is read-only by default.
- Ask before privileged driver/runtime installation, firewall/security changes, destructive operations, data overwrite/restore, external uploads, public exposure or billable resources.
- Back up before migrations and upgrades.
- Never execute arbitrary code from imported model/dataset packages.
- Never claim platform, GPU backend, module or release support until tested on the stated target.
- Never mark a requirement TESTED without a recorded result.
- Do not claim 95% accuracy from architecture alone; use calibrated metrics and human review.

## Development host limitation
The supplied host is Ubuntu 26.04.1 x86_64 under WSL2, i5-3427U (2 cores/4 threads), 1.8 GiB RAM and about 65 GB free on the backing Windows C: volume. GPU status is unknown. This host is suitable for lightweight coding/tests, not full model training or production multi-service deployment. Do not confuse it with the separately mentioned Ubuntu 24.04 VM/server.

## Deferred platforms
Linux, macOS, Docker/cloud, web deployment and mobile companion apps remain in the long-term product architecture but are outside active implementation until Windows EXE/MSI passes its acceptance criteria.
