# Requirement Traceability

| Requirement | Implementation | Test | Evidence / result | Status |
|---|---|---|---|---|
| DESKTOP-001 | src/bdalpr/desktop/; docs/WINDOWS_DESKTOP_SHELL.md | tests/test_desktop_health.py; tests/test_desktop_paths_logging.py; tests/test_desktop_settings.py; tests/test_desktop_qt.py | Run 49193741543: 68 passed, 2 optional skips and Ruff passed on both Windows Server 2022/2025; dedicated PySide6 GUI smoke passed 1/1 on each runner, including settings and background diagnostics inventory. Native Windows 10/11 acceptance and production diagnostic interpretation remain outstanding | IN PROGRESS |
| CORE-001..005 | Architecture and project-state docs | Documentation review pending | Specs exist; complete product implementation and audit pending | IN PROGRESS |
| ENV-001 (parent) | src/bdalpr/environment/ | Native Windows hardware/runtime matrix pending | Basic probes exist; full Windows inventory and runtime compatibility remain outstanding | IN PROGRESS |
| ENV-001a | system_info.py; windows_inventory.py | tests/test_system_info.py; tests/test_windows_inventory.py | Run 49193741543 includes these probes in 68 passing tests on both Windows Server runners; native Windows 10/11 physical-host validation remains outstanding. | IN PROGRESS |
| ENV-001b | hardware.py:get_storage_info | Storage success and unavailable-path tests | Storage probe included in the 17-test Windows CI run 49186157887; native disk-volume matrix pending | IMPLEMENTED |
| ENV-001c | hardware.py:get_gpu_info; Windows CIM adapter discovery | Mocked NVIDIA, AMD, Intel, Apple and Windows CIM tests | Run 49193741543 passed the current mocked probes on both Windows runners; no physical GPU or inference backend has been certified | IN PROGRESS |
| ENV-001d | windows_inventory.py driver version and WMI adapter memory field | CIM parsing tests | Run 49193741543 passed current CIM tests; driver version is best-effort and WMI AdapterRAM is explicitly not trusted as verified VRAM | IN PROGRESS |
| ENV-001e | Not implemented | Runtime compatibility tests TBD | CUDA/ROCm/Intel framework checks not run | NOT STARTED |
| ENV-001f | platform_profile.py | tests/test_platform_profile.py | Platform-profile tests passed in run 49186157887 on windows-2022 and windows-2025; later full CI run 49186771644 also passed 27 tests and Ruff on both | TESTED |
| ENV-001g | windows_prerequisites.py runtime command inventory | tests/test_windows_prerequisites.py | Run 49186868651: 36/36 tests and Ruff passed on windows-2022 and windows-2025; command presence does not prove framework compatibility | TESTED |
| ENV-001h | windows_prerequisites.py service/listener inventory and find_port_conflicts | tests/test_windows_prerequisites.py | Run 49186868651: 36/36 tests and Ruff passed on both Windows runners; conflict matching requires explicit required ports | TESTED |
| ENV-002 | Installer design not implemented | TBD | TBD | NOT STARTED |
| COMPUTE-* | Not implemented | TBD | TBD | NOT STARTED |
| HUB-* | Not implemented | TBD | TBD | NOT STARTED |
| ALPR-* | Specifications in docs/AI_MODULE_SPECIFICATIONS.md; models not implemented | TBD | Documentation only; all 14 module contracts remain required | NOT STARTED |
| LEARN-* | Specification only | TBD | TBD | NOT STARTED |
| DASH-* | Specifications only | TBD | Documentation only; dashboard pages are not implemented | NOT STARTED |
| API-001 | src/bdalpr/backend/api.py; src/bdalpr/backend/schemas.py; docs/BACKEND_DATA_LAYER.md | tests/test_backend_api.py | Run 49196268807 verifies the preceding health API and service foundation; new route tests are awaiting CI. Asset, run, stage, review and audit POST routes now exist with strict request validation and explicit error mapping. Loopback only; authentication/authorization and native Windows acceptance remain outstanding | IN PROGRESS |
| DB-001 | src/bdalpr/backend/config.py; database.py; models.py; repositories.py; services.py; migrations/; docs/BACKEND_DATA_LAYER.md | tests/test_backend_config.py; tests/test_backend_database.py; tests/test_backend_models.py; tests/test_backend_migrations.py; tests/test_backend_postgres.py; tests/test_backend_repositories.py; tests/test_backend_services.py | Run 49196268807: 97 passed, 2 optional skips and Ruff on both Windows runners; PostgreSQL 16 integration verified connection, schema upgrade/table creation/downgrade and transaction-owning service operations across all five core tables. API route/auth integration, managed media storage and backup/restore remain outstanding | IN PROGRESS |
| SEC-* | Policy documented; technical controls not implemented | TBD | Documentation only | IN PROGRESS |

A requirement may be marked TESTED only after its test has run successfully and evidence is recorded. Mocked inventory tests do not prove a physical GPU or runtime is available.
