# Project State

**Project:** BD-ALPR Autonomous Learning AI  
**Repository:** https://github.com/monirwork111-droid/BD-ALPR  
**Current phase:** Phase 0 — Foundation  
**Current milestone:** 0.4 — Storage and GPU candidate discovery  
**Last verified:** 2026-12-14

## Verified facts
- GitHub repository is accessible through the connected integration; default branch is `main`; visibility verified PRIVATE.
- CI run `49183604502` for commit `9563e3fb55796de28da54f264ae33ec60ef368a4` passed package installation, 2 pytest tests, and Ruff.
- Read-only storage capacity and GPU candidate discovery code has been committed to `main`; expanded unit tests are committed, but the latest CI run is pending.

## Implemented
- Read-only OS, release, architecture, processor label, logical CPU count, and best-effort RAM detection.
- Read-only filesystem total/used/free capacity inspection for a selected path, returning None when unavailable.
- GPU candidate discovery through available `nvidia-smi`, `rocm-smi`, Linux `lspci`, and Apple Silicon architecture signals.
- GPU candidates explicitly state that CUDA/ROCm/MPS/Intel runtime compatibility is unverified.
- Unit tests cover storage success/unavailable paths, NVIDIA, AMD, Intel Linux, Apple Silicon candidate, no GPU tools, probe failure, and JSON-serializable output.

## Verification status
- Baseline CI: PASSED, run `49183604502` (2 tests, Ruff passed).
- First Phase 0.4 CI attempt: pytest passed; Ruff identified two test-style issues (PLR0402 and PIE807).
- Both lint findings were corrected and test imports consolidated in subsequent commits; a fresh CI run for the corrected commit is still required.
- Physical Ubuntu server inspection: NOT DONE.
- Physical GPU/driver/VRAM detection: NOT VERIFIED on user's host.
- CUDA/ROCm/Apple MPS/Intel framework compatibility: NOT IMPLEMENTED / NOT VERIFIED.
- Windows/macOS/Linux real-hardware matrix: NOT COMPLETE.
- No drivers or system settings were installed or changed by these probes.

## Remaining work
- Verify latest CI run after Phase 0.4 changes.
- Inspect Ubuntu host safely before any installation.
- Expand platform-specific GPU and storage coverage based on actual host evidence.
- Continue to adaptive compute and installer design only after environment detection is validated.

## Not yet implemented
- Full installer, adaptive compute, runtime compatibility engine, model/dataset hub, 14 production AI modules, API, dashboard, database migrations, autonomous learning, and Drive integration.

Never mark a requirement TESTED without a recorded test and result. Mocked hardware tests do not prove physical hardware availability. Never report target metrics as achieved metrics.

## Product direction decision (2026-12-14)
- User confirmed the target experience: automate routine workflows and deliver the complete product through one integrated all-in-one software application.
- Detailed requirements are recorded in `docs/ALL_IN_ONE_AUTOMATION_REQUIREMENTS.md`.
- This is a product requirement/architecture decision, not an implementation claim. Installer, unified dashboard, orchestration, training, backup/recovery, and the 14 production AI modules remain pending until implemented and tested.
- High-impact, privileged, destructive, billable, privacy-sensitive, and production-impacting actions must request explicit approval; routine reversible operations should be automated.


## User host inspection — 2026-12-14
- User-provided read-only diagnostics identify Ubuntu 26.04.1 LTS (Resolute), x86_64, running under WSL2 (Microsoft-standard WSL2 kernel mount and Windows C: drive mounted at /mnt/c).
- CPU: Intel Core i5-3427U, 2 cores / 4 threads.
- Linux reports 1.8 GiB RAM and 1 GiB swap.
- Linux root filesystem reports a 1 TB virtual ext4 disk with about 955 GB available; the backing Windows C: volume reports 134 GB total and about 65 GB available. Treat the Windows backing volume as the practical capacity constraint, not the apparent 1 TB WSL virtual capacity.
- GPU status is UNKNOWN, not confirmed absent: nvidia-smi and rocm-smi are unavailable and lspci is not installed. No GPU runtime/driver compatibility was verified.
- Python 3.14.4 is present. Project dependency compatibility with Python 3.14 has not yet been validated.
- Docker and Docker Compose are not installed.
- This host is suitable for lightweight development, documentation, and small tests. It is not a suitable target for full multi-service deployment or substantial AI training with the currently reported 1.8 GiB RAM and older dual-core CPU.
- Do not install Docker, databases, GPU drivers, or other long-running services on this host until existing Windows/WSL workloads and the user's intended deployment role are confirmed.


## Platform-specific product architecture decision (2026-12-14)
- User explicitly requested separate platform-specific builds while retaining one complete all-in-one software experience and automating routine work.
- Target platforms: Windows 10/11 x64 (EXE/MSI), Linux x86_64/ARM64 (DEB/RPM/AppImage or guided installer), macOS Apple Silicon/Intel (DMG/PKG), Docker/VPS/cloud (versioned containers + Compose), responsive web, iOS/iPadOS and Android companion clients, and ARM64 edge Linux where dependencies/hardware are validated.
- Shared AI/business logic, API contracts, database schema, model/dataset formats, and dashboard experience remain common. Platform-specific adapters handle OS services, permissions, package formats, hardware/runtime discovery and mobile capabilities.
- Online and offline installation are required where technically and legally feasible. Mobile clients focus on monitoring, human review/correction, alerts and media submission; full model training runs on a supported desktop/server/remote worker.
- Detailed target architecture is documented in docs/PLATFORM_SPECIFIC_ARCHITECTURE.md. Roadmap was expanded to separate shared architecture, platform installers, clients and production validation.
- This is an architecture decision only. No platform-specific installer, desktop app, web/mobile client, production backend, or complete all-in-one application has been implemented yet.

## User-provided development host report (2026-12-14)
- Ubuntu 26.04.1 LTS x86_64 running under WSL2; CPU Intel Core i5-3427U, 2 cores/4 threads; RAM 1.8 GiB, swap 1 GiB.
- WSL root filesystem reports approximately 955 GB free, but Windows C: backing volume has approximately 65 GB free; treat backing storage as the practical constraint.
- No NVIDIA or AMD utility was found; GPU is UNKNOWN rather than proven absent. lspci is not installed. Docker/Compose are not installed.
- Python 3.14.4 is present; compatibility with project dependencies is not yet validated.
- Appropriate for lightweight coding and tests only. Do not use as the production training host or install long-running databases/containers/drivers before checking existing workloads and obtaining user approval.


## Phase 0.5 — Platform profile detection (2026-12-14)
- Added `src/bdalpr/environment/platform_profile.py` for read-only host family, architecture, environment, and installer-family hints.
- Detects Windows (EXE/MSI hints), Linux (DEB/RPM/AppImage hints, with WSL/container marker detection), macOS (DMG/PKG hints), and unknown OS (no installer hints).
- Every profile explicitly reports `requires_native_platform_validation`; package hints do not claim that an installer exists or that the OS/version is supported.
- Added six mocked unit tests in `tests/test_platform_profile.py`.
- Source and tests committed to main: `2c38c1d` and `8dbb8e3`.
- CI status for the latest test commit has not yet surfaced; do not mark this milestone TESTED until CI passes.
- This is host identification only; it does not install software, detect all Linux distributions, prove CPU/GPU runtime compatibility, or provide native platform coverage.


## Cross-platform CI matrix added (2026-12-14)
- Updated GitHub Actions to run the shared Python test/lint workflow on Ubuntu 24.04, Windows 2025, and macOS 15 with Python 3.11.
- Workflow change committed as `db23bca`.
- The commit's workflow run/status has not yet appeared in the connected GitHub results. Cross-platform CI is configured but not yet verified as passing.
