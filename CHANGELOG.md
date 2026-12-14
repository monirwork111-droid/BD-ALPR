# Changelog

All notable project changes are recorded here. This project is under active development; entries do not imply a production release.

## 2026-12-14
- Verified corrected foundation in GitHub Actions run 49186157887: 17/17 tests and Ruff passed on both Windows Server 2022 and 2025.
- Added read-only Windows CIM inventory for OS/build, CPU/core counts, total visible memory and display adapters.
- Added defensive CIM JSON parsing and tests for malformed/unavailable data, single/multiple GPU payloads and non-Windows behavior.
- Integrated Windows CIM display adapters into GPU candidate reporting. WMI AdapterRAM is not treated as verified VRAM.
- New CIM inventory commits are awaiting a fresh Windows CI run; no pass is claimed yet.
