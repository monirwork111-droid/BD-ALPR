# Windows EXE and MSI Packaging

## Scope of this first packaging milestone

This milestone packages the currently implemented PySide6 desktop shell so Windows EXE/MSI delivery can be completed first. It does not imply that the 14 AI modules, database provisioning, production dashboard, training, human-review workflows, model/dataset hub, backup/restore or controlled learning are complete. The desktop shell continues to display honest not-implemented states for product features that do not exist yet.

## Outputs

- `BD-ALPR.exe`: PyInstaller onedir application executable inside the application payload folder.
- `BD-ALPR-Setup-<version>.exe`: Inno Setup installer.
- `BD-ALPR-<version>-x64.msi`: WiX Toolset v5 MSI installer.
- `SHA256SUMS.txt`: SHA-256 checksums for the two installers.

The EXE and MSI installers consume the exact same PyInstaller application directory from a single build. Both target Windows x64 and install under Program Files. User settings and logs remain in user-scoped application-data locations.

## Build locally on Windows x64

Prerequisites: Python 3.11 x64, .NET 8 SDK, Inno Setup 6 and internet access for the WiX v5 tool install.

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[desktop,dev,backend]" pyinstaller==6.16.0
.\scripts\package_windows.ps1 -Version 0.1.0
```

Artifacts are written to `dist/installer`.

## CI verification

The `Windows EXE and MSI Release` workflow run 49207416409 completed successfully on Windows Server 2022. It ran pytest (147 passed, 2 skipped) and Ruff, built the PyInstaller payload, performed a packaged-process startup smoke test, compiled the setup EXE and MSI, installed/launched/uninstalled the EXE, installed/repaired/launched/uninstalled the MSI, generated SHA-256 checksums and uploaded the artifact. This is CI evidence, not native Windows 10/11 acceptance.

Run it from GitHub Actions using workflow_dispatch or by pushing a packaging/source change to main. Successful artifacts are retained for 30 days. Verified artifact: [BD-ALPR-Windows-x64-0.1.0](https://github.com/monirwork111-droid/BD-ALPR/actions/runs/49207416409/artifacts/16715442296).

## Install behavior

- Inno Setup and MSI are per-machine x64 installers using Program Files.
- Both create a Start Menu shortcut. The setup EXE optionally creates a desktop shortcut.
- MSI uses a stable UpgradeCode and major-upgrade handling.
- Inno Setup uses a stable AppId and its normal version-aware upgrade/uninstall behavior.
- Application settings and logs are stored separately from the installation directory.
- No services, firewall rules, drivers, database servers or external network listeners are installed by this desktop-shell package.

## Release limitations and acceptance still required

- The automated packaging workflow targets Windows Server 2022; it is not native Windows 10/11 client acceptance. Separate upgrade tests for both installer technologies are also still required.
- Clean Windows 10 and Windows 11 x64 acceptance remains required before declaring the installers fully release-ready.
- Code signing is not configured. Installers remain unsigned until a valid project signing identity and protected CI secret are supplied.
- The setup EXE and MSI installation lifecycle tests run on the CI runner; independent clean-machine verification is still required.
- The desktop shell is not the finished BD-ALPR AI application. It is the currently implemented desktop foundation packaged for Windows. The full product requirements remain in force for subsequent development.
