
## 2026-12-19 — Windows CI console evidence capture
- Inspected current main source and latest documented CI failure. Windows release run 49810096235/job 153464573598 executed 324 tests; plate validation and desktop API client each reported a failure, and Qt process aborted at the Model Hub background API worker test. Pytest/Ruff step failed; PyInstaller and EXE/MSI packaging/lifecycle steps skipped. Job metadata does not expose full assertion tracebacks or downloadable logs.
- Updated `.github/workflows/windows-ci.yml` to run pytest with Python faulthandler and save pytest/Ruff console output, structured reports and explicit exit codes in diagnostics artifacts. Requirement WIN-CI-004 added. This is a workflow source change only; its Windows runner execution and artifact contents are pending.
- No source test rerun, new EXE/MSI, or native Windows 10/11 client acceptance was performed in this run. Do not infer pass/fail of current source tests until diagnostics are retrieved.
