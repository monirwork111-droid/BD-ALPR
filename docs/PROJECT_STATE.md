
## 2026-12-19 — Windows CI console evidence capture
- Inspected current main source and latest documented CI failure. Windows release run 49810096235/job 153464573598 executed 324 tests; plate validation and desktop API client each reported a failure, and Qt process aborted at the Model Hub background API worker test. Pytest/Ruff step failed; PyInstaller and EXE/MSI packaging/lifecycle steps skipped. Job metadata does not expose full assertion tracebacks or downloadable logs.
- Updated `.github/workflows/windows-ci.yml` to run pytest with Python faulthandler and save pytest/Ruff console output, structured reports and explicit exit codes in diagnostics artifacts. Requirement WIN-CI-004 added. This is a workflow source change only; its Windows runner execution and artifact contents are pending.
- No source test rerun, new EXE/MSI, or native Windows 10/11 client acceptance was performed in this run. Do not infer pass/fail of current source tests until diagnostics are retrieved.

## 2026-12-20 — Windows CI diagnostics artifact review
- Downloaded and inspected diagnostics artifact from run 50493951217/job 155802508084, tested commit 8bbebc6339f2556da76c926bf70fec75ce4056c. Runner, checkout, acceptance-policy self-test, Python setup, dependency installation and diagnostics upload succeeded.
- Pytest collected 363 tests, then two failures in tests/test_bangladesh_plate_validation.py and tests/test_desktop_api_client.py, followed by fatal native Python abort at tests/test_desktop_qt.py:356 in test_model_hub_import_button_uses_background_api_worker. Process exit was 3; JUnit XML was not produced after fatal abort.
- Ruff exited 1 and its JSON report contains multiple findings including import modernization/order, unused imports, export ordering and unused noqa directives. No Ruff pass is claimed.
- Windows probe ran on Windows Server 2022 Datacenter x64, 15.99 GiB RAM and 78.66 GiB C: free. x64, free-space and read-only checks passed; supported Windows 10/11 client-family check correctly failed for Server. This is CI-host evidence, not client acceptance.
- No source defect was changed because assertion tracebacks are not preserved and the Qt crash root cause remains unknown. Next: isolate/reproduce validator and API tests, investigate Qt worker lifecycle, fix Ruff findings, then rerun CI. Packaging remains blocked.


## 2026-12-22 — Isolate Qt crash from core Windows test suite
- Inspected main at 33c349b3b43abc2e47d34bedadff91ae67bc67bf and the existing CI/workflow docs before editing. Latest documented diagnostics from run 50493951217: 363 tests collected, validator/API client failures, Qt fatal abort at tests/test_desktop_qt.py:356, Ruff exit 1; exact assertion tracebacks remain unknown.
- Updated `.github/workflows/windows-ci.yml` to execute tests excluding `tests/test_desktop_qt.py` in one process and Qt tests in a separate process. Each gets independent JUnit and console artifacts; their exit codes are persisted through step outputs, then combined with Ruff into a hard gate. Always-upload diagnostics retain evidence after failures.
- Added WIN-CI-005 and updated traceability/changelog. Workflow source is committed; the resulting GitHub runner execution and artifact evidence are pending. No local Windows tests, new installer, or clean Windows 10/11 acceptance were performed.
- Windows EXE/MSI remains the only active release target. Packaging stays blocked until source tests and Ruff pass.


## 2026-12-23 — Final Decision calibration guard
- Inspected latest main and Windows CI run 51065011671/job 157670723778 artifact 17549792579. Core pytest reported 14 failed, 341 passed, 2 skipped. Among the failures, `test_final_decision_does_not_auto_accept_uncalibrated_scores` demonstrated a safety-policy defect: confidence 0.99 with no calibration evidence was auto-accepted.
- Updated `decide_recognition` to require explicit `confidence_calibrated=True`; default is false and adds `confidence_not_calibrated`, routing the result to NEED_REVIEW. Updated the threshold-passing acceptance test to explicitly indicate calibrated input. Added ALPR-006 and traceability.
- Source and test changes committed to main. No local execution performed on the constrained Ubuntu 26.04 WSL2 host; targeted/full Windows CI verification pending. Other 13 failures, Qt suite, Ruff and installer packaging remain unresolved/not reached. No EXE/MSI or clean Windows 10/11 acceptance claimed.


## 2026-12-24 — Mixed-script digit auto-accept defect fixed in source
- Inspected current main (before source change: 3b3346ea2a4117fdcba80d1cd9b2b23d3c412e74), repository metadata and actual Windows CI run 51348402412, CI run 51348402432, and matrix run 51348402362. All three completed with failure; source verification remains blocked.
- Windows release run 51348402412: policy self-test and dependency setup passed; project tests failed, so standalone app, EXE, MSI, install/upgrade/repair/uninstall, checksums and release artifact upload were skipped.
- Core Windows test evidence: 13 failed, 342 passed, 8 skipped. Confirmed one concrete defect in `src/bdalpr/alpr/validation/bangladesh_plate.py`: `_digit_script_warnings` existed but was not applied to series/serial text. Mixed Bengali and ASCII digits were translated to ASCII and could incorrectly produce ACCEPTED. Applied script warnings to both fields; warning-driven result is REVIEW_REQUIRED. Existing regression test `test_mixed_digit_scripts_are_never_auto_accepted` covers this.
- Source fix commit: 912ce82edc4e87562715d1eab58a2f910fc11b1c. Added ALPR-007, traceability and changelog. Native/local test execution not performed on constrained Ubuntu 26.04 WSL2 host; Windows CI triggered by main push and rerun pending.
- Other unresolved failures include API client error handling, OCR charset validation, YOLOX test output/NMS, duplicate pipeline handler registration, unimplemented-stage status, plate detector output decoding, vehicle detection empty-result messaging, video sampling bounds, Qt fatal abort at tests/test_desktop_qt.py:356, and Ruff/integration lint failures. Do not claim those fixed.
- Windows EXE/MSI remains sole active release target. No installer artifacts or clean Windows 10/11 client acceptance evidence exist for this source state.
