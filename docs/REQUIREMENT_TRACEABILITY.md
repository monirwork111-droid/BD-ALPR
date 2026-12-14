# Requirement Traceability

| Requirement | Implementation | Test | Evidence / result | Status |
|---|---|---|---|---|
| CORE-001..005 | Architecture and project-state docs | Documentation review pending | Specs exist; complete product implementation and audit pending | IN PROGRESS |
| ENV-001 (parent) | src/bdalpr/environment/ | Native Windows hardware/runtime matrix pending | Basic probes exist; full Windows inventory and runtime compatibility remain outstanding | IN PROGRESS |
| ENV-001a | system_info.py | tests/test_system_info.py | 11 tests passed in CI run 49185683149 on both Windows runners | IMPLEMENTED |
| ENV-001b | hardware.py:get_storage_info | Storage success and unavailable-path tests | Latest workflow stopped after the platform-profile failure; test result not independently verified on corrected head | IMPLEMENTED |
| ENV-001c | hardware.py:get_gpu_info | Mocked NVIDIA, AMD, Intel Linux, Apple candidate, no-tool and probe-failure tests | Mock tests only; no physical GPU verification | IMPLEMENTED |
| ENV-001d | Partial NVIDIA driver/VRAM; vendor-specific details may be unavailable | Vendor-specific tests | Runtime utility output only; coverage/platform matrix incomplete | IN PROGRESS |
| ENV-001e | Not implemented | Runtime compatibility tests TBD | CUDA/ROCm/MPS/Intel framework checks not run | NOT STARTED |
| ENV-001f | platform_profile.py | tests/test_platform_profile.py | Previous CI failed 1 container-detection test on both Windows runners (16 passed, 1 failed). Cross-platform test fix committed in d2b3b74 and 427a28a; corrected-head CI pending | IN PROGRESS |
| ENV-002 | Installer design not implemented | TBD | TBD | NOT STARTED |
| COMPUTE-* | Not implemented | TBD | TBD | NOT STARTED |
| HUB-* | Not implemented | TBD | TBD | NOT STARTED |
| ALPR-* | Specifications in docs/AI_MODULE_SPECIFICATIONS.md; models not implemented | TBD | Documentation only; all 14 module contracts remain required | NOT STARTED |
| LEARN-* | Specification only | TBD | TBD | NOT STARTED |
| DASH-* / API-* / DB-* | Specifications only | TBD | Documentation only | NOT STARTED |
| SEC-* | Policy documented; technical controls not implemented | TBD | Documentation only | IN PROGRESS |

A requirement may be marked TESTED only after its test has run successfully and evidence is recorded. Mocked inventory tests do not prove a physical GPU or runtime is available.
