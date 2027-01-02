# Requirement Traceability

| Requirement | Implementation | Test | Evidence / result | Status |
|---|---|---|---|---|
| WIN-PACK-008 | scripts/package_windows.ps1: AMD64-only host preflight | Native Windows PowerShell invocation on AMD64, ARM64 and x86 hosts | Source now rejects any PROCESSOR_ARCHITECTURE value other than AMD64. Native Windows execution matrix has not yet run. | IN PROGRESS |
| WIN-CI-002 | .github/workflows/windows-ci.yml: pytest JUnit XML, Ruff JSON and exit-code summary uploaded in always-run diagnostics | Windows CI run with test/lint success and failure paths | Workflow source updated; new workflow execution and artifact contents not yet verified. | IN PROGRESS |

| WIN-CI-003 | `.github/workflows/windows-ci.yml` test diagnostics and packaging gate | Windows run with assertion failures and Qt process abort | Run 49810096235 / job 153464573598: 324 collected; validator and desktop API client each show a failure; Qt test process aborts at `test_model_hub_import_button_uses_background_api_worker` line 356; packaging skipped. Root assertion tracebacks not available. | IN PROGRESS |

| WIN-CI-004 | `.github/workflows/windows-ci.yml`: capture pytest/Ruff console logs and run pytest with `-X faulthandler` | Windows runner test assertion failure and Qt native process abort | Workflow source updated to capture console output as artifacts; execution/artifact inspection pending. | IN PROGRESS |

| WIN-CI-002 | .github/workflows/windows-ci.yml: pytest JUnit XML, Ruff JSON and exit-code summary | Windows CI success/failure paths | Run 50493951217 uploaded artifact 17312291918; pytest exit 3 and Ruff exit 1. Reports retained, no pass claimed. | IN PROGRESS |
| WIN-CI-003 | .github/workflows/windows-ci.yml: failure/crash diagnostics and packaging gate | Windows run with assertion failures and Qt abort | Run 50493951217/job 155802508084: 363 collected; validator and desktop API client failures; fatal abort at tests/test_desktop_qt.py:356. Assertion root causes unknown; packaging skipped. | IN PROGRESS |
| WIN-CI-004 | .github/workflows/windows-ci.yml: pytest faulthandler and pytest/Ruff console logs | Windows runner assertion failure and native Qt abort | Artifact 17312291918 includes pytest-console.log, ruff-console.log, ruff-report.json, test-summary.txt, commit.txt and Windows probe. Upload succeeded; tests and Ruff failed. | IN PROGRESS |

| WIN-CI-005 | `.github/workflows/windows-ci.yml`: separate non-Qt and Qt pytest steps with per-suite JUnit/console artifacts and persisted exit-code gate | Windows CI run with both suites and intentional failure capture | Workflow source updated; runner execution and report artifacts pending. | IN PROGRESS |

| ALPR-006 | `src/bdalpr/alpr/recognition_logic.py:decide_recognition` requires `confidence_calibrated=True` before automatic acceptance; default is fail-closed | `tests/test_recognition_logic.py::test_final_decision_does_not_auto_accept_uncalibrated_scores` and `test_final_decision_accepts_only_threshold_passing_complete_inputs` | Source fix and test update committed; targeted Windows CI rerun pending. | IN PROGRESS |

| ALPR-007 | `src/bdalpr/alpr/validation/bangladesh_plate.py`: `_digit_script_warnings` now applied to series and serial fields; warnings make result `REVIEW_REQUIRED` | `tests/test_bangladesh_plate_validation.py::test_mixed_digit_scripts_are_never_auto_accepted` | Windows CI run 51348402362 at tested commit cf5e4c: test failed because helper existed but was not used. Fix committed in 912ce82; targeted/full Windows CI verification pending. | IN PROGRESS |

| WIN-CI-006 | `tests/test_desktop_api_client.py::test_publisher_key_client_rejects_oversized_or_non_ascii_key` uses an actual `0xFF` byte for the non-ASCII case | Windows CI run after fixture correction; verify ASCII PEM rejection occurs before any API connection | Previous run 51593953326 at `912ce82`: test passed oversized check but second case sent literal ASCII `\\xff` to API and got connection refused instead of expected local ASCII validation. Fixture corrected in `ebb9b396`; rerun pending. | IN PROGRESS |

| WIN-CI-007 | `.github/workflows/windows-ci.yml`: Qt and Ruff steps use `always()` gated on successful dependency installation, independent of core test outcome | Windows run where core tests fail but dependencies install; verify Qt and Ruff steps still execute and final gate remains failed | Workflow correction committed as 992d40c; runner execution and artifacts pending. | IN PROGRESS |


| WIN-CI-007 / WIN-CI-008 | `.github/workflows/windows-ci.yml`: Qt and Ruff execute after core failure if dependencies succeeded; diagnostics uploaded after failures/crash | Windows CI run 52114984475, job 161146400172; inspect artifact 17977339560 | Verified: core exit 1, Qt exit 3 (fatal abort at tests/test_desktop_qt.py:356), Ruff exit 1; 9 diagnostic files uploaded, SHA-256 ZIP `e4dab863b24339096781912079683921e82db04aa563bd176586ff230630fee0`. Core pytest: 11 failed, 344 passed, 2 skipped. 67 Ruff findings. Workflow diagnostics behavior passed; source verification failed. | IN PROGRESS |


| INGEST-003 | `src/bdalpr/storage/video_sampling.py`: omitted sample limit defaults to `min(DEFAULT_MAX_SAMPLED_FRAMES, max_decoded_frames)`; explicit invalid limits still reject | `tests/test_video_sampling.py::test_default_sample_limit_adapts_to_smaller_decode_budget` and `test_sampling_rejects_invalid_limits` | Source/test committed 2026-12-29; not run locally due constrained WSL2; Windows CI evidence pending. | IN PROGRESS |

| WIN-ACC-002 | `scripts/windows_acceptance_probe.ps1::Test-SupportedWindowsPlatform` checks Windows 10/11 caption, X64 architecture and CIM `ProductType=1`; JSON probe reports `os_product_type`. Self-test now includes workstation, Server 2022/2025, domain-controller, ARM64, x86 and unknown-caption cases. | Windows CI self-test (9 policy cases) plus native Windows 10/11 acceptance probe | Source committed 2026-12-30; PowerShell/Windows execution and actual client acceptance pending. | IN PROGRESS |

| WIN-ACC-002 | `scripts/windows_acceptance_probe.ps1` 9-case self-test; `.github/workflows/windows-release.yml` validates the same case count | Windows CI policy self-test and release preflight | CI run 52760566078 passed the 9-case self-test on Windows Server 2022 x64. Release run 52760566000 failed because its hard-coded expected count remained 8; corrected to 9 in commit `37df8472b735ebd145f355b7319ebe6df71dbe0d`. Corrected release rerun pending. This verifies policy logic on a runner, not Windows 10/11 client acceptance. | IN PROGRESS |


| WIN-ACC-003 | `.github/workflows/windows-ci.yml` and `.github/workflows/windows-release.yml`: both self-test count guards match the 9 cases in `scripts/windows_acceptance_probe.ps1` | Windows CI and release preflight run after workflow correction | CI workflow mismatch discovered by current-main inspection; CI guard corrected in commit `384aa349ddde962590b183406e9299434b121478`. Corrected runner results pending; no release acceptance claimed. | IN PROGRESS |

| WIN-ACC-003 | `.github/workflows/windows-ci.yml`: `@($result.cases).Count -ne 9` guard matches the 9 probe cases | Windows CI run after commit `3088276efd2db4f0257751d6d3dd6f6afc734928` | First workflow edit changed the message but left numeric guard at 8; subsequent source inspection caught and corrected this exact mismatch. Runner verification pending. | IN PROGRESS |

| WIN-CI-009 | `src/bdalpr/alpr/recognition_logic.py`: use `collections.abc.Sequence` and `max()` for temporal winner selection while retaining the existing (vote count, lexical text) tie-break | Existing `tests/test_recognition_logic.py` temporal consensus and conflict tests | Windows CI run 52974890906 / artifact 18334340759 at commit 3088276: Ruff reported 67 findings, including UP035 and FURB192 in this file. Correction committed as 77f4be5; targeted and full Windows rerun pending. No lint pass claimed. | IN PROGRESS |


| WIN-CI-010 | `src/bdalpr/alpr/recognition_logic.py::combine_temporal_observations` retains vote-count then lexical tie-break; `tests/test_recognition_logic.py::test_temporal_consensus_tie_break_is_deterministic` | Windows source CI after 2027-01-02 test addition | Regression test committed; execution evidence pending. No CI/test pass claimed. | IN PROGRESS |
