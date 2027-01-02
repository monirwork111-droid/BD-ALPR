## 2026-12-29 — Adapt default video sampling to caller decode budget
- Inspected current main and latest documented state before editing: `9bb7f8fbe6fe72a03d4418d712d5ad50783af68`. Fetched Windows CI run 52114984475 diagnostics artifact 17977339560 and verified prior result: core pytest 11 failed, 344 passed, 2 skipped; isolated Qt exit 3 fatal abort at tests/test_desktop_qt.py:356; Ruff exit 1 with 67 findings; diagnostics upload succeeded. Windows Server 2022 x64 probe is not Windows 10/11 client acceptance.
- Targeted the recorded video sampling bound failure. In `src/bdalpr/storage/video_sampling.py`, omitted `max_sampled_frames` now resolves to `min(DEFAULT_MAX_SAMPLED_FRAMES, max_decoded_frames)`, so lowering the decode budget alone no longer triggers a default-parameter conflict. Explicit invalid or over-budget limits still fail closed.
- Added `tests/test_video_sampling.py::test_default_sample_limit_adapts_to_smaller_decode_budget`; existing explicit-limit rejection test remains. Source commit `57ac3f674350f8945d636647d7d883175da7e2dd`; regression test commit `efd62d30fdd8cd30a516f88f4a758c2fc2197e10`.
- Added INGEST-003 and updated traceability/changelog. No tests run locally on constrained Ubuntu 26.04 WSL2; source and regression test await Windows CI. No installer generated. EXE/MSI and clean Windows 10/11 acceptance remain blocked by source/Qt/Ruff failures.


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


## 2026-12-25 — Windows CI artifact review and test-fixture correction
- Inspected repository metadata/current main and latest documented commit `1bfc815bc759b390b2f9b3f046269427f102feb2`; repository visibility is Public, default branch main. Reviewed Windows CI run 51593953326, release run 51593953200 and matrix run 51593953240, all completed failure.
- Downloaded CI diagnostics artifact 17770672643 (SHA-256 `4a0e7673b520fef3132ed874718a3896d70817cef476d22eacb4d84ed30db26f`) for commit 912ce82. Core tests: 12 failures, 342 passed, 1 skipped; pytest exit 1. Failures include publisher-key validation fixture, OCR charset, YOLOX decode/NMS, pipeline duplicate handler registration, not-implemented stage status, plate detector output decode, vehicle empty-result messaging and video sampling bounds. The mixed-digit validation regression was not listed among failures.
- Concrete test issue: publisher-key non-ASCII test passed literal ASCII characters `\\xff` instead of actual byte `0xFF`; call reached API and failed with connection refused rather than the intended local ASCII PEM validation. Corrected fixture in `tests/test_desktop_api_client.py`, commit `ebb9b39672afe4d7aa97c0876702fd0ce7d17a88`. This does not alter API source or claim implementation defect fixed.
- Release run 51593953200: environment/dependency setup passed, source tests failed; PyInstaller, EXE/MSI build, install/upgrade/repair/uninstall and artifact upload skipped. Matrix run 51593953240: Windows 2022/2025 tests and Qt smoke failed; PostgreSQL connection succeeded but Ruff failed. Server 2022 x64 probe passed architecture/free-space/read-only checks and correctly rejected Server as a Windows 10/11 client.
- Native local tests not run; constrained WSL2 host unchanged. Next: run Windows CI against fixture fix, then take one source defect at a time. No installers or clean Windows 10/11 client acceptance evidence.


## 2026-12-27 — Keep independent Windows diagnostics running after core failure
- Inspected repository metadata and latest main before editing: `ed7bc79e8a8c376ce6be75ab1ba535832ddbca6c`, public visibility, default branch main. Inspected Windows CI/release workflows, requirements, traceability, changelog and read-only acceptance probe.
- Retrieved job details for Windows CI run 51794584129: runner, checkout, acceptance self-test, Python and dependency setup passed; non-Qt pytest failed; Qt test and Ruff steps were skipped; read-only context and diagnostics artifact upload succeeded. Existing artifact 17852670006 SHA-256 `626d6ba958f72bb9daa46295c723c8aa8b7583a2915b889024e18109e18a1a16` covers the prior run's evidence but does not contain Qt/Ruff results because those steps were skipped.
- Updated `.github/workflows/windows-ci.yml` so Qt and Ruff run with `if: always()` after core failure, but only when dependency installation succeeded. This avoids noisy dependent failures if setup itself fails. Final gate still combines core, Qt and Ruff exit codes.
- Added WIN-CI-007, traceability and changelog. Workflow commit `992d40c324a558d551ee6432d1d502f9f5e5d185`. New run/artifact verification pending; no source tests, Ruff, installer or Windows 10/11 acceptance pass claimed.
- Latest release workflow inspected: Windows 2022, Python 3.11 x64, PyInstaller onedir, Inno Setup EXE and WiX x64 MSI use `dist/app/BD-ALPR` payload. Build and lifecycle steps remain gated by full pytest/Ruff. EXE/MSI identity, clean client acceptance, offline install, upgrade/repair/uninstall remain unverified.


## 2026-12-28 — Windows CI independent diagnostics artifact inspected
- Inspected latest main (before documentation update: 706f0f9c15fa488b7ddcb9e4b9266bccdc33bfbe), Windows CI workflow, release workflow, acceptance probe and current requirements/traceability. Retrieved run 52114984475 job 161146400172 and downloaded artifact 17977339560 from GitHub Actions.
- Artifact ZIP SHA-256: `e4dab863b24339096781912079683921e82db04aa563bd176586ff230630fee0`; contains 9 files: commit, core pytest console/JUnit, Qt console, Python version, Ruff report/console, test summary, Windows probe.
- Real Windows x64 runner evidence: Python 3.11.9, Windows Server 2022 Datacenter, x64, 15.99 GiB RAM, 78.17 GiB C: free. Acceptance self-test passed; supported Windows 10/11 client check correctly failed on Server; x64, free-space and read-only checks passed.
- Core pytest: 11 failed, 344 passed, 2 skipped (6.15s), exit 1. Failures: OCR charset empty token; YOLOX decode/NMS x3; duplicate vehicle_tracking registration x2; NOT_IMPLEMENTED stage expected but SKIPPED; ONNX plate detector decode/NMS x2; vehicle empty-result warning; video sampling default bound. Qt isolated run: exit 3 fatal abort at tests/test_desktop_qt.py:356 in Model Hub background API worker. Ruff: exit 1, 67 findings. Workflow correctly ran Qt and Ruff after core failure and uploaded diagnostics; source gate remains failed.
- No source code fix, new installer, or clean Windows 10/11 client acceptance in this run. Next: one targeted runtime defect fix with focused regression test, then Windows CI. Packaging remains blocked.


## 2026-12-30 — Require workstation product type in Windows acceptance probe
- Inspected current `main` before editing: `33abf1525673aad847d28b841badc86c1ad7bbcb` (latest commit dated 2026-12-29 13:47:32 UTC), repo metadata, latest project state, requirements, traceability, changelog, Windows CI/release workflows, release plan and read-only probe. Repository default branch main; visibility public.
- Prior latest documented runner evidence remains Windows CI run 52114984475 / artifact 17977339560: core 11 failed, 344 passed, 2 skipped; Qt exit 3 fatal abort at `tests/test_desktop_qt.py:356`; Ruff exit 1 with 67 findings. Diagnostics uploaded. That runner was Windows Server 2022 x64, not Windows 10/11 client acceptance.
- Updated `scripts/windows_acceptance_probe.ps1` to require caption Windows 10/11, architecture X64, and `Win32_OperatingSystem.ProductType=1` workstation. Server/domain-controller product types fail even if a misleading caption is supplied. Probe reports `os_product_type`; policy self-test now covers 9 cases.
- Source commit `f44fc6883baef9e24d18260e88d465e266575971`. Added WIN-ACC-002 and traceability/changelog. GitHub CI is not yet verified for this commit; local WSL2 cannot execute native PowerShell/Windows acceptance. No tests, installer or release pass claimed.
- Next: verify the self-test and full CI on a real Windows runner; continue one source failure at a time only after diagnostics. EXE/MSI remains blocked by existing pytest/Qt/Ruff failures. Clean Windows 10/11 client tests, offline install, upgrade/repair/uninstall and shared payload checks remain pending.


## 2026-12-30 — Synchronize release workflow acceptance self-test count
- Following source commit `f44fc6883baef9e24d18260e88d465e266575971`, inspected actual Windows CI/release run jobs. Windows CI run `52760566078` passed the 9-case acceptance-policy self-test and dependency setup is still in progress. Release run `52760566000` failed specifically at acceptance-policy validation because `.github/workflows/windows-release.yml` still expected 8 cases; all Python/.NET/Inno/dependency/test/PyInstaller/EXE/MSI/lifecycle steps skipped.
- Updated release workflow count guard to 9; commit `37df8472b735ebd145f355b7319ebe6df71dbe0d`. This corrects the workflow mismatch introduced by the expanded probe test matrix. Corrected run evidence pending.
- Windows CI result is still running. No source test pass, installer build, upgrade/repair/uninstall verification, offline installation or clean Windows 10/11 acceptance is claimed. The Server 2022 runner only validates the self-test policy.


## 2026-12-31 — Windows CI self-test count mismatch corrected
- Inspected current `main` before editing: latest commit `2893d9909c8d305fb5ad6067794de8b63b888202` (2026-12-30). Repository is public, default branch `main`; private-repository assumption does not match GitHub metadata.
- Probe self-test contains 9 cases. Release workflow already checks 9, but `.github/workflows/windows-ci.yml` still checked 8. Updated CI guard to 9 in commit `384aa349ddde962590b183406e9299434b121478`.
- No local test executed (Ubuntu 26.04 WSL2 constrained host); no Windows runner result fetched after this commit yet. Source test suite remains previously failing (11 failed/344 passed/2 skipped), isolated Qt fatal abort at `tests/test_desktop_qt.py:356`, Ruff exit 1/67 findings. No EXE/MSI or clean Windows 10/11 client acceptance is claimed.
- Next: verify the corrected CI/release preflight on a Windows runner; then fix one evidence-backed source failure at a time. Windows x64 EXE/MSI remains the only active release target.

## 2026-12-31 — Final numeric guard correction
- Source review after commit `384aa349ddde962590b183406e9299434b121478` found the initial workflow edit changed only the message text; the numeric case-count condition still required 8. Fixed `@($result.cases).Count -ne 9` in commit `3088276efd2db4f0257751d6d3dd6f6afc734928`.
- Current CI probe case count and release preflight expected count are both intended to be 9. Need verify latest `main` workflow content and obtain a Windows Actions run for this commit. No tests, packaging, EXE/MSI or Windows 10/11 acceptance pass claimed.

## 2027-01-01 — Target two Ruff findings in temporal OCR consensus
- Inspected repository metadata and current main files before editing. Repository `monirwork111-droid/BD-ALPR`, default branch `main`, visibility `public`. The latest Windows CI diagnostics artifact tested commit `3088276efd2db4f0257751d6d3dd6f6afc734928`.
- Retrieved Windows CI run 52974890906/job 164019585354 and Windows release run 52760654295/job 163300241400. Release preflight and dependency setup passed, but project tests failed; PyInstaller, EXE/MSI creation and installer lifecycle steps were skipped.
- Downloaded artifact 18334340759 and verified SHA-256 `75718b727cf015b6bbe58cfbd8803416ac969c31bac8baf5268d2fbadd106026`. Core pytest: 10 failed, 346 passed, 2 skipped. Failures: ONNX CTC charset validation; YOLOX decoding/NMS (3); duplicate vehicle_tracking registration (2); unimplemented stage status; plate detector decoding/NMS (2); vehicle empty-result warning. Qt suite exit 3, fatal abort at `tests/test_desktop_qt.py:356`. Ruff exit 1 with 67 findings.
- One targeted lint correction in `src/bdalpr/alpr/recognition_logic.py`: import `Sequence` from `collections.abc`; replace `sorted(...)[0]` with `max(...)` using the same `(vote count, lexical text)` key. This preserves winner/tie-break behavior while addressing UP035 and FURB192. Source commit `77f4be571bbdee30a5783da285e736902e1b05b2`.
- Added WIN-CI-009 and updated traceability/changelog. No local test run on constrained Ubuntu 26.04 WSL2; focused and full Windows CI rerun pending. Other 65 Ruff findings and all listed test/Qt failures remain unresolved. No installer, offline install, upgrade/repair/uninstall or clean Windows 10/11 client acceptance is claimed.
- Next: inspect current Windows CI result for commit `77f4be5`; continue with one source/test failure at a time. Windows x64 EXE/MSI remains the only active release target.

## 2027-01-02 — Temporal OCR deterministic tie-break regression
- Re-inspected repository metadata and latest main before editing. The 2027-01-01 source change in `recognition_logic.py` replaced descending sort with `max()` using the same `(vote_count, lexical_text)` key.
- Added `tests/test_recognition_logic.py::test_temporal_consensus_tie_break_is_deterministic` to explicitly protect lexical tie-breaking and confirm disagreement remains review-required. Test commit: recorded in GitHub history for this date.
- Added WIN-CI-010 and updated traceability/changelog. No local tests run on the constrained WSL2 host; Windows CI execution is pending. Existing source, Qt and Ruff failures remain unresolved until new evidence proves otherwise. No EXE/MSI build or Windows 10/11 client acceptance claimed.
