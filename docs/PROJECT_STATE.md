# Project State

**Project:** BD-ALPR Autonomous Learning AI  
**Repository:** https://github.com/monirwork111-droid/BD-ALPR  
**Active release target:** Windows 10/11 x64 EXE + MSI only  
**Current phase:** Windows foundation / CI stabilization  
**Last reviewed:** 2026-12-14

## User-approved delivery priority
Deliver one integrated Windows application through EXE and MSI. Both installers must install the same application version. Linux, macOS, Docker/cloud, web deployment and mobile targets are deferred until Windows release acceptance passes.

## Latest verified repository state
- Latest main commit at review: 427a28afbacc18aad73249f4fb654f9be802a946 (test: make container probe mock platform independent).
- Previous commit: d2b3b742cd3595d5ca506108e5d3258a00ca5236 isolates host path checks behind a helper.
- Latest observed Windows CI for prior head 5813a29e55507e1e1547ef1be96a7f86c788b4b7, run 49185683149, failed on both windows-2022 and windows-2025.
- Each runner collected 17 tests: 16 passed, 1 failed. Failure: test_linux_profile_detects_container; Windows Path string representation caused the test's POSIX path assertion to fail.
- The implementation/test correction is committed in the two commits above. A CI run for the corrected head has not yet been observed; do not mark it tested until a fresh run passes.
- Earlier baseline run 49183604502 passed package installation, 2 pytest tests and Ruff, but it predates expanded tests and is not evidence for the current head.

## Implemented foundation (not a completed application)
- Read-only host profile detection for OS family, architecture, environment and installer-family hints.
- Read-only system probes for OS/release, CPU, logical CPUs, best-effort RAM, storage and GPU candidates.
- Mock-based tests for platform and system probes.
- Requirements, architecture, traceability, security, dashboard and AI module specifications.

## Not implemented
- Full Windows host probes for OS build, CPU/RAM, GPU/VRAM/driver, storage, runtimes, services and port conflicts.
- Desktop shell, startup/shutdown lifecycle, settings, logs and health UI.
- Backend orchestration, PostgreSQL data layer, safe migrations and managed media/model storage.
- Backup/restore and recovery workflows.
- Adaptive CPU/GPU inference and training runtime, job queue and checkpoints.
- Production implementations of all 14 independent AI modules.
- Dashboard, model/dataset hub, analytics, diagnostics, audit and human review.
- Controlled learning, verified-correction gate, independent evaluation, approval, model versioning and rollback.
- Windows EXE bootstrapper and MSI, offline install, prerequisites, upgrade/repair/uninstall.
- Clean Windows 10/11 x64 acceptance and release artifact verification.

## Next incomplete milestone
1. Obtain a fresh Windows CI result for corrected head 427a28afbacc18aad73249f4fb654f9be802a946; fix any remaining failures and record passing evidence.
2. Complete read-only Windows environment probes and tests.
3. Continue in the Windows delivery order in docs/WINDOWS_RELEASE_PLAN.md.

## Safety and verification
- Environment inspection is read-only by default.
- Ask before privileged driver/runtime installation, firewall/security changes, destructive operations, data overwrite/restore, external uploads, public exposure or billable resources.
- Back up before migrations and upgrades.
- Never execute arbitrary code from imported model/dataset packages.
- Never claim platform, GPU backend, module or release support until tested on the stated target.
- Never mark a requirement TESTED without a recorded passing result.
- Do not claim 95% accuracy from architecture alone; use calibrated metrics and human review.

## Development host limitation
The previously supplied host was Ubuntu 26.04.1 x86_64 under WSL2, i5-3427U (2 cores/4 threads), 1.8 GiB RAM and about 65 GB free on the backing Windows C: volume. It is suitable for lightweight coding/tests, not full model training or production multi-service deployment. Do not confuse it with the separately mentioned Ubuntu 24.04 VM/server.

## Deferred platforms
Linux, macOS, Docker/cloud, web deployment and mobile remain in long-term product architecture but are outside active implementation until Windows EXE/MSI acceptance criteria pass.
