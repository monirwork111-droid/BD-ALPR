# Windows Desktop Shell

## Scope
The first Windows application shell uses PySide6 and is launched through the `bd-alpr` console entry point or Python module entry point. The current shell is a UI foundation, not a completed ALPR product.

## Development setup
Requirements: Windows 10/11 x64 is the target for native validation; Python 3.11 or newer is required for development.

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[desktop,dev]"
bd-alpr
```

Alternative launch:

```powershell
python -m bdalpr.desktop
```

## Current shell behavior
- Native resizable desktop window with Overview and feature navigation tabs.
- Read-only OS, CPU, memory, architecture, environment and current filesystem capacity summary.
- Manual refresh of the host summary.
- Functional Settings tab with system/light/dark theme and DEBUG/INFO/WARNING/ERROR log-level preferences.
- Settings are stored in a versioned JSON file under the current user's BD-ALPR config directory. Invalid or unknown settings are rejected and preserved; valid writes use an atomic replace.
- User-scoped config, data, logs, cache, models, datasets and backups directories are created only when the app initializes logging or saves settings.
- UTF-8 rotating logs are bounded to 5 MiB per file with three backup files; startup, shutdown and window-close events are recorded according to the selected log level.
- Diagnostics tab runs the existing read-only Windows prerequisite inventory on a QThread worker, so the Qt event loop remains responsive during the bounded PowerShell probe.
- The diagnostics view lists discovered runtime commands, selected service state/start type and up to 50 TCP listeners. It explicitly does not certify runtime compatibility or infer application port conflicts.
- Live Recognition now has a workflow page for selecting an image/video, uploading it to the authenticated loopback API, creating/executing a pipeline run, refreshing saved run history and inspecting all 14 persisted stage results. AVI/MP4 files also expose a separate Sample video frames action that uploads the source, requests bounded sampling, and displays the persisted frame index, timestamp, dimensions, SHA-256 and derived asset path. Selecting a frame retrieves its registered image through an authenticated, hash-verified API stream and displays a scaled preview.
- API calls run on a QThread worker; the UI remains responsive during upload and run orchestration. The optional API token field is session-only; when blank, the client reads the current user's Windows Credential Manager token or the process environment token.
- API URLs are restricted to loopback hosts. The local API must already be running (`bd-alpr-api`) with PostgreSQL configured and migrations applied.
- The frame table previews selected stored frames; stage overlays and per-stage AI evidence remain pending. The page does not capture cameras or perform trained ALPR inference. Until model handlers are registered, it displays the actual not_implemented/skipped stage states.

## Runtime and release notes
- PySide6 is an optional dependency group so non-GUI tests and tooling do not install the GUI runtime.
- A dedicated PySide6 smoke test creates the real window, inspects the navigation tabs and checks the explicit non-implemented state. It passed on Windows Server 2022 and 2025 CI runners in run 49187429346.
- The standard CI job also verifies health reporting and missing-PySide6 guidance in run 49187439702.
- Standard Windows CI run 49192758915 passed 55 tests, one expected optional-GUI skip and Ruff on both Windows Server 2022 and 2025 runners.
- The dedicated PySide6 GUI smoke in run 49192758915 passed 1/1 on both runners, including settings persistence and the Diagnostics tab's background inventory display.
- Clean native Windows 10 and Windows 11 client acceptance has not yet been performed.
- EXE/MSI packaging, signing, offline dependencies, upgrade/repair/uninstall and rollback are not implemented.
- Before distribution, review PySide6 and all bundled dependency licenses and redistribution obligations.

## Next implementation work
1. Verify the Live Recognition upload/run/history integration in Windows CI and add end-to-end API-client tests.
2. Add trusted image/video decoding, stage artifact previews and reproducible inference records.
3. Implement trained model handlers and connect stage-by-stage evidence without fabricating confidence or OCR results.
4. Verify the complete shell on clean Windows 10/11 x64.
