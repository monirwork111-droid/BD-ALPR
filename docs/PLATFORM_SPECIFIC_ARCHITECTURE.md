# Platform-Specific Product Architecture

**Project:** BD-ALPR Autonomous Learning AI  
**Status:** Architecture decision; implementation pending  
**Date:** 2026-12-14

## 1. Product rule

BD-ALPR is one product with one feature set, one shared domain model, one API contract, one database schema, one model/dataset package format, and one unified user experience. Each operating system receives its own native installer, runtime adapter, permissions flow, and release artifact. Platform-specific packaging must not create separate incompatible products or duplicate AI/business logic.

## 2. Supported platform targets

| Target | Deliverable | Primary role | Compute policy |
|---|---|---|---|
| Windows 10/11 x64 | Signed EXE/MSI installer | Full local application, cameras, review, training where hardware allows | NVIDIA CUDA only after runtime verification; supported CPU fallback |
| Linux x86_64/ARM64 | DEB/RPM where supported, AppImage or guided installer | Full local/server application | CUDA/ROCm/Intel/CPU only when exact runtime is verified |
| macOS Apple Silicon/Intel | Signed and notarized DMG/PKG where release infrastructure permits | Desktop review, pipeline, supported local inference/training | Apple Silicon MPS only after runtime test; CPU fallback |
| Docker / VPS / cloud | Versioned container images and Compose deployment; optional remote worker | Headless API, dashboard, database/storage, job workers | CPU/GPU worker profiles; cloud resources are opt-in and billable |
| Web browser | Responsive web dashboard served by the application | Cross-platform administration, review, analytics, training/job monitoring | Browser is a client, not a substitute for native GPU drivers |
| iOS / iPadOS | Companion app or installable web client | Remote monitoring, review, approve/correct, alerts, camera/image submission | Not a full local model-training host |
| Android | Companion app or installable web client | Remote monitoring, review, approve/correct, alerts, camera/image submission | Not a full local model-training host |
| ARM64 edge Linux | ARM64 package/container where dependencies support it | Camera-side capture/inference and remote-worker role | CPU/NPU/GPU only when supported and benchmarked |

Support is claimed per tested OS release, architecture, and hardware/runtime combination—not merely because a package can be built.

## 3. Shared core and platform adapters

Keep shared logic in platform-neutral packages:
- domain models, pipeline contracts, validation rules, orchestration, job state, audit events;
- installer manifest and dependency policy;
- environment capability schema and compute scheduler;
- model/dataset package formats and integrity validation;
- API schemas, database migrations, and UI design system.

Implement adapters separately:
- Windows service/process management, filesystem paths, permissions, signing, CUDA discovery;
- Linux systemd/user services, package formats, filesystem/udev permissions, CUDA/ROCm/Intel discovery;
- macOS launch services, sandbox/permissions, signing/notarization, MPS discovery;
- container health checks, volumes, secrets, networking, GPU passthrough;
- mobile notifications, secure authentication, camera/media capture, offline queue and synchronization.

Never fork the AI/business logic per operating system. Platform-specific code is limited to OS integration, packaging, capabilities, and tested runtime adapters.

## 4. One application experience

All clients connect to the same versioned API and present one coherent product:
- unified sign-in, roles, navigation, settings, notifications, jobs, audit and diagnostics;
- the same 16 dashboard areas already defined in the product specification;
- the same 14-stage BD-ALPR pipeline and independent module identities;
- identical model/dataset import-export contracts;
- mobile layouts expose appropriate review and monitoring functions without pretending that mobile devices host the full training stack.

A single-node local installation must work without Kubernetes. Docker Compose is the initial server deployment target. Remote workers are optional extensions managed from the same dashboard.

## 5. Platform-specific installation flows

### Windows
1. Detect Windows edition/build, x64/ARM64, CPU, RAM, storage, GPU and driver.
2. Check permissions, disk space, ports, services and conflicting dependencies.
3. Offer standard-user mode where possible; request elevation only for required operations.
4. Install application-managed runtime/services, initialize database and storage, configure startup.
5. Run health checks and an end-to-end sample pipeline test.
6. Save install report and provide repair/uninstall/rollback.

### Linux
1. Detect distribution, version, architecture, init system, package manager and libc.
2. Check permissions, disk, ports, services, GPU runtime and existing databases.
3. Install only supported application-managed packages; never replace system GPU drivers silently.
4. Configure user/system services only with clear consent.
5. Initialize database/storage, run self-tests and record package/service state.
6. Provide package-aware update, repair, uninstall and rollback.

### macOS
1. Detect macOS version, architecture, available memory/storage and Apple Silicon/Intel.
2. Check signing, Gatekeeper, privacy permissions and runtime availability.
3. Install signed/notarized application package when available.
4. Configure launch agent/background worker only with consent.
5. Validate API, storage, database and sample inference; report MPS only after actual test.
6. Provide safe update, repair and uninstall.

### Docker / VPS / cloud
1. Preflight OS, Docker Engine/Compose, ports, DNS/TLS, storage, memory and GPU passthrough.
2. Generate or validate a deployment configuration and secrets without printing secrets.
3. Preview billable resources and external exposure; require approval before provisioning, opening access or starting paid resources.
4. Deploy version-pinned services with health checks and persistent volumes.
5. Apply migrations with backup/rollback plan, run smoke tests and register workers.
6. Expose dashboard securely and support backup/restore and versioned upgrades.

### Web, iOS and Android
1. Detect browser/device capabilities and provide responsive client experience.
2. Authenticate through the shared identity/API; use secure token storage and role permissions.
3. Support review, correction, alerts, camera/media submission and synchronization.
4. Clearly show server connection state and queued/offline actions.
5. Do not install server databases, GPU drivers or training runtimes on mobile devices.

## 6. Automatic operation policy

Automatically perform bounded, reversible actions: environment scan, compatibility checks, application-managed dependency installation after installation mode is enabled, database migrations with backup safeguards, health checks, job scheduling, resource monitoring, checkpoints, safe retries, log collection, integrity verification and configured backups.

Require explicit approval for privileged driver/kernel/firewall/security changes, destructive data actions, live restore/overwrite, external data uploads, public network exposure, credential/permission changes, billable cloud resources, and production model promotion. Every sensitive action must show impact, dry-run/preview, rollback plan and audit record.

Offline installers must include a tested dependency manifest and required redistributables/models where licensing permits. If an artifact cannot legally or technically be bundled, the installer must disclose it and provide a verified acquisition/import route. No silent network dependency.

## 7. Compatibility and release matrix

Maintain a machine-readable platform matrix with:
- OS name/version, architecture, package format and installer version;
- Python/runtime/framework versions and dependency lock;
- CPU/GPU model, driver, CUDA/ROCm/MPS/other runtime and tested backend;
- install, upgrade, uninstall, repair, offline, backup and restore results;
- pipeline smoke-test result, inference benchmark, resource limits and known issues.

CI must run platform-independent tests on every change and native integration/package tests on available Windows, Linux and macOS runners. Hardware-specific GPU claims require matching real hardware tests; mocked tests only verify probe logic.

## 8. Proposed repository organization

    apps/
      desktop/                 # Unified desktop shell
      web/                     # Responsive dashboard
      mobile/                  # iOS/Android companion client
    services/
      api/                     # Shared FastAPI API
      supervisor/              # Jobs, workers, health, recovery
    packages/
      core/                    # Platform-neutral domain and pipeline
      contracts/               # API, module and package schemas
      environment/             # Capability detection
      compute/                 # Adaptive runtime/scheduling
      model_hub/               # Model and dataset packages
      ui/                      # Shared UI components/tokens
    platforms/
      windows/                 # Windows adapters and packaging
      linux/                   # Linux adapters and packaging
      macos/                   # macOS adapters and packaging
      containers/              # Docker/Compose deployment
      ios/                     # Mobile client integration
      android/                 # Mobile client integration
    installers/
      manifests/               # Versioned install/dependency manifests
      offline/                 # Offline bundle assembly
    tests/
      unit/
      integration/
      platform/
      hardware/

This is a target organization, not a claim that these directories or deliverables already exist. The existing source tree may be migrated incrementally with tests.

## 9. Delivery order

1. Freeze shared architecture, module contracts, platform support policy and compatibility matrix.
2. Finish lightweight environment detection and CI quality gates.
3. Build the shared backend, dashboard shell, database/storage and job supervisor.
4. Implement Windows and Linux developer/test installers first; preserve macOS/container/mobile contracts from the beginning.
5. Add macOS packaging and Docker/Compose server deployment.
6. Add responsive web and mobile companion clients.
7. Add hardware-specific compute adapters only after real-host tests.
8. Complete 14 AI modules, training/review/model hub, controlled learning and production hardening.
9. Release only platforms with passing native install, upgrade, uninstall, recovery and end-to-end tests.

## 10. Current host limitation

The user's supplied host report is Ubuntu 26.04.1 under WSL2, x86_64, 2 cores/4 threads, 1.8 GiB reported RAM, 1 GiB swap, no confirmed GPU runtime, Python 3.14.4 and no Docker. The Windows C: backing volume has about 65 GB free despite the WSL virtual root reporting about 955 GB free. This host is for lightweight development and tests only until separately validated; it is not the reference production server or training benchmark host.
