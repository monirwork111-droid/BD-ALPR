# Project State

**Project:** BD-ALPR Autonomous Learning AI  
**Active release target:** Windows 10/11 x64 EXE + MSI only  
**Current phase:** Windows environment inventory  
**Last reviewed:** 2026-12-14

## Delivery priority
Deliver one integrated Windows application through EXE and MSI. Both installers must install the same application version. Linux, macOS, Docker/cloud, web deployment and mobile targets are deferred until Windows release acceptance passes.

## Latest verified CI
- Corrected foundation passed GitHub Actions run 49186157887 (run 49).
- Both Windows Server 2022 and Windows Server 2025 jobs passed.
- Each runner: 17 pytest tests passed; Ruff reported "All checks passed".
- This verifies the commit tested by run 49. It does not verify later Windows CIM inventory changes.
- Workflow: https://github.com/monirwork111-droid/BD-ALPR/actions/runs/49186157887

## Implemented foundation
- Read-only host profile detection for OS family, architecture and environment.
- Basic OS, CPU, logical CPU and best-effort memory reporting.
- Storage capacity reporting.
- GPU candidate discovery via nvidia-smi / rocm-smi and Linux lspci.
- New Windows CIM inventory: OS caption/version/build/architecture, CPU name/core counts, total visible memory, display adapter names and driver versions.
- Windows WMI AdapterRAM is explicitly labelled unreliable/unverified and is not reported as verified VRAM.
- Windows CIM display adapters are integrated into GPU candidate inventory.
- Mock-based tests for parser behavior, unavailable probes, GPU candidate conversion and safety.
- Project requirements, architecture, traceability, security, dashboard and 14-module specifications.

## Current unverified changes
- Windows CIM inventory and GPU integration have been committed after CI run 49.
- CI for the newest source/test commits has not yet been observed. Do not mark those changes TESTED until a fresh Windows workflow passes.
- Native physical Windows 10/11 host inventory has not yet been manually validated; CI tests use mocked CIM payloads.

## Not implemented
- Full Windows runtime compatibility checks for CUDA, ROCm, Intel and CPU inference.
- Runtime/service/port-conflict prerequisite checks.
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
1. Verify current Windows CIM inventory changes on both Windows CI runners.
2. Complete read-only Windows runtime/service/port prerequisite inventory.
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
