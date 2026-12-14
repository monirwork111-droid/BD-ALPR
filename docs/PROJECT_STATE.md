# Project State

**Project:** BD-ALPR Autonomous Learning AI  
**Active release target:** Windows 10/11 x64 EXE + MSI only  
**Current phase:** Windows desktop shell foundation  
**Last reviewed:** 2026-12-14

## Delivery priority
Deliver one integrated Windows application through EXE and MSI. Both installers must install the same application version. Linux, macOS, Docker/cloud, web deployment and mobile targets are deferred until Windows release acceptance passes.

## Latest verified CI
- GitHub Actions run 49187439702 (run 86) passed on both Windows Server 2022 and Windows Server 2025.
- Each runner: 40 pytest tests passed, 1 optional Qt test skipped because the standard test job intentionally does not install PySide6; Ruff reported "All checks passed".
- Dedicated GUI smoke run 49187429346 (run 85) installed PySide6 and created/inspected the real Qt window: 1/1 test passed on each Windows Server 2022 and 2025 runner.
- These runs verify source tests, shell health reporting, optional dependency handling, and real Qt window/tab creation under the Qt offscreen platform plugin.
- Windows prerequisite inventory was separately verified in run 62 with 36/36 tests on both runners.
- Standard tests: https://github.com/monirwork111-droid/BD-ALPR/actions/runs/49187439702
- PySide6 GUI smoke: https://github.com/monirwork111-droid/BD-ALPR/actions/runs/49187429346

## Implemented foundation
- Read-only host profile detection for OS family, architecture and environment.
- Basic OS, CPU, logical CPU and best-effort memory reporting.
- Storage capacity reporting.
- GPU candidate discovery via nvidia-smi / rocm-smi and Linux lspci.
- New Windows CIM inventory: OS caption/version/build/architecture, CPU name/core counts, total visible memory, display adapter names and driver versions.
- Windows WMI AdapterRAM is explicitly labelled unreliable/unverified and is not reported as verified VRAM.
- Windows CIM display adapters are integrated into GPU candidate inventory.
- Mock-based tests for parser behavior, unavailable probes, GPU candidate conversion and safety.
- Read-only Windows prerequisite inventory added for runtime/tool executable presence, selected PostgreSQL/Redis/Docker/WSL/BD-ALPR service metadata, and TCP listeners. Port conflicts are computed only when an explicit required-port list is supplied; this implementation passed run 62 CI.
- Initial PySide6 desktop shell scaffold added with Overview, feature-navigation placeholders, read-only host health summary, refresh action and honest not-implemented states. PySide6 is optional; launch commands and current limits are documented in docs/WINDOWS_DESKTOP_SHELL.md.
- Added a dedicated Windows CI job that installs PySide6 and creates/inspects the real Qt window on Windows Server 2022 and 2025; both GUI smoke jobs passed in run 85.
- Project requirements, architecture, traceability, security, dashboard and 14-module specifications.

## Current unverified changes
- Real Qt window creation is verified on Windows Server 2022/2025 CI runners, but clean native Windows 10 and Windows 11 client acceptance has not yet been performed.
- Native physical Windows 10/11 host inventory has not yet been manually validated; CI tests run on Windows Server 2022/2025 and use mocked PowerShell/CIM payloads.
- Executable discovery confirms only command presence/path; CUDA, ROCm, Intel and CPU inference framework compatibility remains unverified.

## Not implemented
- Full Windows runtime compatibility checks for CUDA, ROCm, Intel and CPU inference; executable presence alone is not runtime compatibility.
- Native Windows 10/11 validation of runtime/service/port inventory and real-world port ownership.
- Full desktop application lifecycle, persistent settings/logging, diagnostics integration and production dashboard; only the initial navigation shell and host summary are present.
- Backend orchestration, PostgreSQL data layer, safe migrations and managed media/model storage.
- Backup/restore and recovery workflows.
- Adaptive CPU/GPU inference and training runtime, job queue and checkpoints.
- Production implementations of all 14 independent AI modules.
- Dashboard, model/dataset hub, analytics, diagnostics, audit and human review.
- Controlled learning, verified-correction gate, independent evaluation, approval, model versioning and rollback.
- Windows EXE bootstrapper and MSI, offline install, prerequisites, upgrade/repair/uninstall.
- Clean Windows 10/11 x64 acceptance and release artifact verification.

## Next incomplete milestone
1. Smoke-test the real PySide6 window on native Windows 10 and Windows 11 x64 client installations.
2. Add persistent application data/configuration/log directories, controlled shutdown and non-blocking diagnostics integration.
3. Build backend/data, backup/recovery, adaptive inference and the 14 AI modules.
4. Build and test EXE and MSI only after the application lifecycle and data safety are in place.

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
