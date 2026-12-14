# Roadmap — Windows-first delivery

## Current release target: Windows 10/11 x64
The first deliverable is one integrated BD-ALPR Windows application distributed as EXE and MSI. Linux, macOS, Docker/cloud, web deployment and mobile clients are deferred until Windows is complete and verified.

## Windows delivery sequence
1. Foundation and Windows CI.
2. Read-only Windows OS, CPU, RAM, GPU/VRAM/driver candidate, storage, runtime, service and port-conflict detection.
3. Launchable desktop shell with startup/shutdown, settings, logs and health status.
4. Backend, local data layer, safe database migrations, media/model storage and backup/restore.
5. Adaptive CPU/GPU runtime, model loading, inference/training jobs, checkpoints and resource limits.
6. Implement the 14 independent ALPR modules with inspectable outputs, metrics and honest failure states.
7. Unified dashboard: pipeline, module detail, training, datasets, model hub, human review, analytics, diagnostics, audit and settings.
8. Controlled learning: verified corrections, active learning, retraining/evaluation, approval, versioning and rollback.
9. EXE bootstrapper and MSI: online/offline setup, prerequisite checks, install/upgrade/repair/uninstall, shortcuts, permissions, logs and rollback.
10. Clean Windows 10 and Windows 11 x64 acceptance tests, security checks and release artifact verification.

## Deferred targets
Linux, macOS, Docker/VPS/cloud, web deployment and Android/iOS companion apps are postponed. Their specifications remain documented, but no implementation work is allocated until Windows EXE/MSI acceptance criteria pass.

## Windows release acceptance criteria
- EXE and MSI install the same application version.
- Fresh supported Windows 10/11 x64 installation succeeds without developer tools.
- Prerequisites are checked before changes; privileged/destructive actions require approval.
- App starts, reports health and stops cleanly.
- Data/configuration/log/model/backup locations and permissions are documented.
- Upgrade, repair, rollback and uninstall are tested.
- Offline install works for legally redistributable bundled components; other prerequisites have clear acquisition instructions.
- All 14 pipeline stages report real outputs or explicit not-yet-implemented/error states; no fake success.
- Human review works; unverified predictions never enter supervised training.
- Windows CI passes and native Windows 10/11 acceptance evidence is recorded.
- Artifacts have checksums; code signing is enabled only with a valid signing identity.

A package build alone does not prove a production-ready application. Do not mark criteria complete without implementation and test evidence.
