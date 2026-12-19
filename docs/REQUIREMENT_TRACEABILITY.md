# Requirement Traceability

| Requirement | Implementation | Test | Evidence / result | Status |
|---|---|---|---|---|
| WIN-PACK-008 | scripts/package_windows.ps1: AMD64-only host preflight | Native Windows PowerShell invocation on AMD64, ARM64 and x86 hosts | Source now rejects any PROCESSOR_ARCHITECTURE value other than AMD64. Native Windows execution matrix has not yet run. | IN PROGRESS |
| WIN-CI-002 | .github/workflows/windows-ci.yml: pytest JUnit XML, Ruff JSON and exit-code summary uploaded in always-run diagnostics | Windows CI run with test/lint success and failure paths | Workflow source updated; new workflow execution and artifact contents not yet verified. | IN PROGRESS |

| WIN-CI-003 | `.github/workflows/windows-ci.yml` test diagnostics and packaging gate | Windows run with assertion failures and Qt process abort | Run 49810096235 / job 153464573598: 324 collected; validator and desktop API client each show a failure; Qt test process aborts at `test_model_hub_import_button_uses_background_api_worker` line 356; packaging skipped. Root assertion tracebacks not available. | IN PROGRESS |

| WIN-CI-004 | `.github/workflows/windows-ci.yml`: capture pytest/Ruff console logs and run pytest with `-X faulthandler` | Windows runner test assertion failure and Qt native process abort | Workflow source updated to capture console output as artifacts; execution/artifact inspection pending. | IN PROGRESS |
