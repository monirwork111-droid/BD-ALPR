# Roadmap — Windows-first delivery

## Immediate priority: Windows EXE and MSI
The first active milestone is to package the currently implemented PySide6 desktop shell and complete the Windows installer lifecycle. This is a packaging-first delivery step, not a declaration that the full BD-ALPR product is complete.

1. Build a standalone x64 application payload with PyInstaller.
2. Build a setup EXE with Inno Setup 6.
3. Build an MSI with WiX Toolset 4 from the same application payload.
4. Verified in run 49207416409: startup, EXE install/launch/uninstall, MSI install/repair/launch/uninstall, checksum generation and artifact upload passed on Windows Server 2022. Separate upgrade behavior tests remain to be added.
5. Perform clean Windows 10 and Windows 11 x64 acceptance and document evidence (pending).

## Full BD-ALPR product sequence after packaging
1. Backend and local data layer, safe database migrations, media/model storage, backup/restore and recovery.
2. Adaptive CPU/GPU runtime, model loading, inference/training jobs, checkpoints and resource limits.
3. Implement all 14 independent ALPR modules with inspectable outputs, metrics and honest failure states.
4. Unified dashboard: pipeline, module detail, training, datasets, model hub, human review, analytics, diagnostics, audit and settings.
5. Controlled learning: verified corrections, active learning, retraining/evaluation, approval, versioning and rollback.
6. Complete product security, per-user identity/RBAC, retention and operational recovery.

## Deferred targets
Linux, macOS, Docker/VPS/cloud, web deployment and Android/iOS companion apps remain postponed until the Windows-first product requirements are met.

## Windows installer acceptance criteria
- EXE and MSI install the same application version and exact same PyInstaller payload.
- Fresh supported Windows 10/11 x64 installation succeeds without developer tools.
- Prerequisites are checked before changes; privileged/destructive actions require approval.
- App starts, reports health and stops cleanly.
- Data/configuration/log/model/backup locations and permissions are documented and kept outside Program Files.
- Upgrade, repair, rollback and uninstall are tested without deleting user data.
- Offline install works for legally redistributable bundled components; other prerequisites have clear acquisition instructions.
- All 14 pipeline stages report real outputs or explicit not-yet-implemented/error states; no fake success.
- Human review works; unverified predictions never enter supervised training.
- Windows CI passes and native Windows 10/11 acceptance evidence is recorded.
- Artifacts have SHA-256 checksums; code signing is enabled only with a valid signing identity.

A successful package build alone does not prove a production-ready application. Do not mark acceptance criteria complete without implementation and test evidence.
