# Daily Development Log

## 2026-12-14 — Phase 0.3 and 0.4 foundation work
- Inspected connected GitHub repository `monirwork111-droid/BD-ALPR`; default branch `main`; repository visibility verified PRIVATE.
- Added project overview, requirement register, traceability, roadmap, architecture, 14-module specification, dashboard specification, testing strategy, security policy, project state, daily log, and .gitignore.
- Added Python package skeleton and read-only OS/CPU/RAM environment inspection.
- Initial CI run `49183023176`: pytest `2 passed`; Ruff failed with SIM102. Corrected the finding.
- CI run `49183604502` for commit `9563e3fb55796de28da54f264ae33ec60ef368a4` completed successfully: package installation passed, pytest `2 passed`, Ruff `All checks passed!`.
- Phase 0.4: added `hardware.py` with read-only filesystem capacity and GPU candidate probes. Supported signals: NVIDIA via `nvidia-smi`, AMD via `rocm-smi`, Intel Linux PCI inventory via `lspci`, and Apple Silicon architecture candidate. No package, driver, or system setting changes are performed.
- Added unit tests for storage success/failure and GPU vendor/no-tool/probe-failure paths. These are mocked command-output tests, not physical hardware certification.
- Split ENV-001 into subrequirements ENV-001a..e; parent remains IN PROGRESS until runtime and platform matrix checks are complete.
- Latest Phase 0.4 CI run is pending at the time of this log update.
- No Ubuntu host or Google Drive integration has been inspected or configured.

## Next
1. Verify Phase 0.4 GitHub Actions result; fix any failures before proceeding.
2. Inspect the Ubuntu host using read-only diagnostics and capture OS/CPU/RAM/storage/GPU/network/ports.
3. Add platform-specific checks based on actual host facts; do not install drivers or services without approval.
4. Continue installer/runtime architecture after hardware facts are available.

## 2026-12-14 — Windows inventory hardening and prerequisites
- Verified run 49186771644 (run 60): 27 pytest tests passed and Ruff passed on both Windows Server 2022 and Windows Server 2025.
- Run 59 had 27 tests pass but failed Ruff due to import ordering in a test; moved imports to module scope and verified the correction in run 60.
- Hardened the fixed PowerShell CIM probe with shell=False, an 8-second timeout, and no ExecutionPolicy override.
- Added windows_prerequisites.py: read-only runtime/tool command discovery, selected service metadata, and TCP listening endpoint inventory.
- Added explicit-port conflict matching; the module does not invent application ports or modify services, firewall, or network settings.
- Added parser, malformed-data, singleton/list, port validation, conflict matching, non-Windows guard, timeout, and shell-free invocation tests.
- Run 49186868651 passed: 36/36 tests and Ruff passed on both Windows Server 2022 and 2025. ENV-001g and ENV-001h are marked TESTED for the mocked Windows inventory behavior.
- Native Windows 10/11 physical-host validation remains outstanding. Current CI uses Windows Server runners and mocked PowerShell/CIM responses.

## Log template
### YYYY-MM-DD — Milestone
- Scope:
- Files changed:
- Tests executed:
- Results/evidence:
- Blockers:
- Next step:
