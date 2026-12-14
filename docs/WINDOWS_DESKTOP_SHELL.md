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
- Explicit not-implemented notices remain for recognition, training, human review, model/dataset hub and production diagnostic interpretation.
- No camera capture, image processing, model loading, training, service installation or background worker is started by this shell.

## Runtime and release notes
- PySide6 is an optional dependency group so non-GUI tests and tooling do not install the GUI runtime.
- A dedicated PySide6 smoke test creates the real window, inspects all seven tabs and checks the explicit non-implemented state. It passed on Windows Server 2022 and 2025 CI runners in run 49187429346.
- The standard CI job also verifies health reporting and missing-PySide6 guidance in run 49187439702.
- Standard Windows CI run 49192758915 passed 55 tests, one expected optional-GUI skip and Ruff on both Windows Server 2022 and 2025 runners.
- The dedicated PySide6 GUI smoke in run 49192758915 passed 1/1 on both runners, including settings persistence and the Diagnostics tab's background inventory display.
- Clean native Windows 10 and Windows 11 client acceptance has not yet been performed.
- EXE/MSI packaging, signing, offline dependencies, upgrade/repair/uninstall and rollback are not implemented.
- Before distribution, review PySide6 and all bundled dependency licenses and redistribution obligations.

## Next implementation work
1. Verify the shell's actual Qt window creation on clean Windows 10/11 x64.
2. Add explicit requirement-based diagnostic interpretation and report only verified compatibility/conflict results.
3. Implement backend orchestration and the data layer before wiring AI pipeline features.
