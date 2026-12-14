# Project State

**Project:** BD-ALPR Autonomous Learning AI  
**Active release target:** Windows 10/11 x64 EXE + MSI only  
**Current phase:** Windows environment inventory  
**Last reviewed:** 2026-12-14

## Delivery priority
Deliver one integrated Windows application through EXE and MSI. Both installers must install the same application version. Linux, macOS, Docker/cloud, web deployment and mobile targets are deferred until Windows release acceptance passes.

## Latest verified CI
- GitHub Actions run 49186771644 (run 60) passed on both Windows Server 2022 and Windows Server 2025.
- Each runner: 27 pytest tests passed; Ruff reported "All checks passed".
- This verifies the Windows CIM inventory, GPU candidate integration, shell-free bounded PowerShell probe, and their mocked tests through the run-60 commit.
- Run 59 failed only at Ruff import ordering after its 27 tests passed; import ordering was corrected and run 60 passed.
- Workflow: https://github.com/monirwork111-droid/BD-ALPR/actions/runs/49186771644

## Implemented foundation
- Read-only host profile detection for OS family, architecture and environment.
- Basic OS, CPU, logical CPU and best-effort memory reporting.
- Storage capacity reporting.
- GPU candidate discovery via nvidia-smi / rocm-smi and Linux lspci.
- New Windows CIM inventory: OS caption/version/build/architecture, CPU name/core counts, total visible memory, display adapter names and driver versions.
- Windows WMI AdapterRAM is explicitly labelled unreliable/unverified and is not reported as verified VRAM.
- Windows CIM display adapters are integrated into GPU candidate inventory.
- Mock-based tests for parser behavior, unavailable probes, GPU candidate conversion and safety.
- Read-only Windows prerequisite inventory added for runtime/tool executable presence, selected PostgreSQL/Redis/Docker/WSL/BD-ALPR service metadata, and TCP listeners. Port conflicts are computed only when an explicit required-port list is supplied.
- Project requirements, architecture, traceability, security, dashboard and 14-module specifications.

## Current unverified changes
- Windows prerequisite inventory source and tests are committed; GitHub Actions runs 49186848570 and 49186868651 are pending verification at the time of this update.
- Do not mark runtime/service/port inventory TESTED until a fresh Windows workflow passes.
- Native physical Windows 10/11 host inventory has not yet been manually validated; CI tests use mocked PowerShell/CIM payloads.

## Not implemented
- Full Windows runtime compatibility checks for CUDA, ROCm, Intel and CPU inference; executable presence alone is not runtime compatibility.
- Native Windows 10/11 validation of runtime/service/port inventory and real-world port ownership.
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
1. Verify Windows prerequisite inventory and port-conflict tests on both Windows CI runners.
2. Review native Windows 10/11 probe behavior and refine only where evidence requires it.
3. Build the launchable Windows desktop shell, then backend/data and AI application layers.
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
