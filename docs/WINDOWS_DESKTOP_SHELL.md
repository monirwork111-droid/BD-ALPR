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
- Explicit not-implemented notices for recognition, training, human review, model/dataset hub, diagnostics integration and persistent settings.
- No camera capture, image processing, model loading, training, service installation or background worker is started by this shell.

## Runtime and release notes
- PySide6 is an optional dependency group so non-GUI tests and tooling do not install the GUI runtime.
- A dedicated PySide6 smoke test creates the real window, inspects all seven tabs and checks the explicit non-implemented state. It passed on Windows Server 2022 and 2025 CI runners in run 49187429346.
- The standard CI job also verifies health reporting and missing-PySide6 guidance in run 49187439702.
- Clean native Windows 10 and Windows 11 client acceptance has not yet been performed.
- EXE/MSI packaging, signing, offline dependencies, upgrade/repair/uninstall and rollback are not implemented.
- Before distribution, review PySide6 and all bundled dependency licenses and redistribution obligations.

## Next implementation work
1. Verify the shell's actual Qt window creation on clean Windows 10/11 x64.
2. Add persistent application data/configuration/log directories and controlled shutdown.
3. Connect diagnostics and health UI to the Windows prerequisite inventory without blocking the UI thread.
4. Implement backend orchestration and the data layer before wiring AI pipeline features.
