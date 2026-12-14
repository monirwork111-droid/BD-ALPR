# Roadmap

## Phase 0 — Foundation
Repository, scope, requirement registry, architecture, standards, CI/test baseline, project state, backup policy. Preserve the single-product/multiple-platform-build decision.

## Phase 1 — Shared application architecture
Define platform-neutral domain contracts, API schemas, unified navigation/design system, identity, jobs, audit, notifications, configuration, and shared storage/database boundaries.

## Phase 2 — Environment Intelligence Engine
OS, hardware, driver, storage, dependency, and capability detection with diagnostics. Add platform adapters and a machine-readable tested compatibility matrix.

## Phase 3 — Adaptive Compute Engine
Backend selection, CPU fallback, resource-aware scheduling, checkpoint/recovery. Enable CUDA/ROCm/MPS/Intel only after runtime compatibility is verified on actual hardware.

## Phase 4 — Universal AI Runtime
Model loading, preprocessing/postprocessing contracts, inference and training job lifecycle.

## Phase 5 — Universal Model & Dataset Hub
ONNX, Safetensors, full training-state packages, dataset packages, integrity and compatibility validation.

## Phase 6 — Unified backend, database, storage and supervisor
FastAPI services, PostgreSQL migrations, managed file storage, job queue/supervisor, health checks, crash recovery and backup/restore.

## Phase 7 — Unified dashboard and clients
One 16-area dashboard and shared UI system. Desktop shell and responsive web client first; mobile companion clients for monitoring/review, not full local training.

## Phase 8 — Platform-specific installers and deployments
- Windows 10/11 x64: EXE/MSI, Windows services/process adapters, permissions, repair/update/uninstall.
- Linux x86_64/ARM64: DEB/RPM/AppImage or guided installer, systemd/user-service integration, repair/update/uninstall.
- macOS Apple Silicon/Intel: DMG/PKG, signing/notarization, launch integration, repair/update/uninstall.
- Docker/VPS/cloud: version-pinned containers and Compose, persistent volumes, secure secrets and optional remote workers.
- Web/iOS/iPadOS/Android: shared API-connected clients with appropriate mobile workflows.
- ARM64 edge Linux: supported package/worker target after dependency and hardware tests.

Every target has online and offline installation paths where technically and legally feasible. Unsupported bundled dependencies must be disclosed with a verified import/acquisition route.

## Phase 9 — BD-ALPR 14-module pipeline
Implement and evaluate one independent module at a time; integrate only through documented contracts. Each stage exposes inspectable evidence and explicit uncertainty/failure states.

## Phase 10 — Human feedback and controlled autonomous learning
Correction routing, active learning, verified-label workflow, retraining, approval, rollback, drift monitoring.

## Phase 11 — Production release
Security, native cross-platform install/upgrade/uninstall/repair/recovery tests, performance benchmarking, deployment, backup/restore, release artifacts. Claim support only for tested OS/version/architecture/hardware combinations.

Every phase requires implementation, tests, evidence, documentation, and a recorded status before closure. The roadmap describes target work, not completed functionality.
