# Requirement Traceability

| Requirement | Implementation | Test | Evidence / result | Status |
|---|---|---|---|---|
| DESKTOP-001 | src/bdalpr/desktop/; docs/WINDOWS_DESKTOP_SHELL.md | tests/test_desktop_health.py; tests/test_desktop_paths_logging.py; tests/test_desktop_settings.py; tests/test_desktop_qt.py | Run 49192758915: 55 passed, 1 optional Qt skip and Ruff passed on both Windows Server 2022/2025; dedicated PySide6 GUI smoke passed 1/1 on each runner, including settings and background diagnostics inventory. Native Windows 10/11 acceptance and production diagnostic interpretation remain outstanding | IN PROGRESS |\n| CORE-001..005 | Architecture and project-state docs | Documentation review pending | Specs exist; complete product implementation and audit pending | IN PROGRESS |
| ENV-001 (parent) | src/bdalpr/environment/ | Native Windows hardware/runtime matrix pending | Basic probes exist; full Windows inventory and runtime compatibility remain outstanding | IN PROGRESS |
| ENV-001a | system_info.py; windows_inventory.py | tests/test_system_info.py; tests/test_windows_inventory.py | Earlier foundation: 17/17 passed on both Windows runners in run 49186157887. New CIM inventory tests are committed after that run; fresh CI pending. | IN PROGRESS |
| ENV-001b | hardware.py:get_storage_info | Storage success and unavailable-path tests | Storage probe included in the 17-test Windows CI run 49186157887; native disk-volume matrix pending | IMPLEMENTED |
| ENV-001c | hardware.py:get_gpu_info; Windows CIM adapter discovery | Mocked NVIDIA, AMD, Intel, Apple and Windows CIM tests | Existing candidate probes covered by run 49186157887; new Windows CIM integration requires fresh CI; no physical GPU verified | IN PROGRESS |
| ENV-001d | windows_inventory.py driver version and WMI adapter memory field | CIM parsing tests | Driver version and adapter memory are best-effort; WMI AdapterRAM explicitly not trusted as VRAM. New tests pending CI. | IN PROGRESS |
| ENV-001e | Not implemented | Runtime compatibility tests TBD | CUDA/ROCm/Intel framework checks not run | NOT STARTED |
| ENV-001f | platform_profile.py | tests/test_platform_profile.py | Platform-profile tests passed in run 49186157887 on windows-2022 and windows-2025; later full CI run 49186771644 also passed 27 tests and Ruff on both | TESTED |
| ENV-001g | windows_prerequisites.py runtime command inventory | tests/test_windows_prerequisites.py | Run 49186868651: 36/36 tests and Ruff passed on windows-2022 and windows-2025; command presence does not prove framework compatibility | TESTED |
| ENV-001h | windows_prerequisites.py service/listener inventory and find_port_conflicts | tests/test_windows_prerequisites.py | Run 49186868651: 36/36 tests and Ruff passed on both Windows runners; conflict matching requires explicit required ports | TESTED |
| ENV-002 | Installer design not implemented | TBD | TBD | NOT STARTED |
| COMPUTE-* | Not implemented | TBD | TBD | NOT STARTED |
| HUB-* | Not implemented | TBD | TBD | NOT STARTED |
| ALPR-* | Specifications in docs/AI_MODULE_SPECIFICATIONS.md; models not implemented | TBD | Documentation only; all 14 module contracts remain required | NOT STARTED |
| LEARN-* | Specification only | TBD | TBD | NOT STARTED |
| DASH-* / API-* / DB-* | Specifications only | TBD | Documentation only | NOT STARTED |
| SEC-* | Policy documented; technical controls not implemented | TBD | Documentation only | IN PROGRESS |

A requirement may be marked TESTED only after its test has run successfully and evidence is recorded. Mocked inventory tests do not prove a physical GPU or runtime is available.
