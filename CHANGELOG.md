# Changelog

All notable project changes are recorded here. This project is under active development; entries do not imply a production release.

## 2026-12-14
- Verified corrected foundation in GitHub Actions run 49186157887: 17/17 tests and Ruff passed on both Windows Server 2022 and 2025.
- Added read-only Windows CIM inventory for OS/build, CPU/core counts, total visible memory and display adapters.
- Added defensive CIM JSON parsing and tests for malformed/unavailable data, single/multiple GPU payloads and non-Windows behavior.
- Integrated Windows CIM display adapters into GPU candidate reporting. WMI AdapterRAM is not treated as verified VRAM.
- Hardened the fixed Windows PowerShell CIM probe: shell disabled, bounded timeout, and no execution-policy override.
- Verified GitHub Actions run 49186771644: 27/27 tests and Ruff passed on both Windows Server 2022 and 2025.
- Added Windows runtime command, selected service, and TCP-listener inventory with explicit-port conflict matching. Verified in GitHub Actions run 49186868651: 36/36 tests and Ruff passed on Windows Server 2022 and 2025. Native Windows 10/11 checks remain outstanding.
- Added the initial optional-PySide6 Windows desktop shell, read-only host health summary, navigation placeholders, refresh action, console entry point and module launch path.
- Documented desktop setup and explicit feature limitations in docs/WINDOWS_DESKTOP_SHELL.md.
- Verified desktop health and optional-dependency error handling in GitHub Actions run 49187213822: 40 passed, 1 optional Qt skip and Ruff passed on both Windows Server 2022 and 2025.
- Added a dedicated PySide6 GUI smoke job. Run 49187429346 installed PySide6 and created/inspected the actual seven-tab Qt window: 1/1 smoke test passed on both Windows Server 2022 and 2025. Native Windows 10/11 client acceptance remains outstanding.
