# Requirement Traceability

| Requirement | Implementation | Test | Evidence / result | Status |
|---|---|---|---|---|
| CORE-001..005 | Architecture and project-state docs | Documentation review pending | Remote files verified; full requirements audit pending | IN PROGRESS |
| ENV-001 (parent) | `src/bdalpr/environment/` | Cross-platform host and runtime test matrix pending | OS/CPU/RAM, filesystem capacity, and candidate GPU probes are implemented; runtime compatibility and real host matrix remain outstanding | IN PROGRESS |
| ENV-001a | `system_info.py` | `tests/test_system_info.py` | CI run pending for latest change; prior baseline CI passed | IMPLEMENTED |
| ENV-001b | `hardware.py:get_storage_info` | Storage success and unavailable-path unit tests | CI run pending | IMPLEMENTED |
| ENV-001c | `hardware.py:get_gpu_info` | NVIDIA, AMD, Intel Linux, Apple Silicon candidate, no-tool and probe-failure unit tests | CI run pending; tests use mocked OS utilities, not physical hardware | IMPLEMENTED |
| ENV-001d | Partial NVIDIA driver/VRAM; AMD/Intel/Apple details may be unavailable | Vendor-specific tests | Runtime utility output only; coverage and platform matrix incomplete | IN PROGRESS |\n| ENV-001f | `platform_profile.py` | `tests/test_platform_profile.py` | Six mocked tests added for Windows/Linux/WSL/container/macOS/unknown profile behavior; CI pending | IMPLEMENTED |
| ENV-001e | Not implemented | Runtime compatibility tests TBD | CUDA/ROCm/MPS/Intel framework checks not yet run | NOT STARTED |
| ENV-002 | Installer design not implemented | TBD | TBD | NOT STARTED |
| COMPUTE-* | Not implemented | TBD | TBD | NOT STARTED |
| HUB-* | Not implemented | TBD | TBD | NOT STARTED |
| ALPR-* | Specifications in `docs/AI_MODULE_SPECIFICATIONS.md`; models not implemented | TBD | Documentation only | NOT STARTED |
| LEARN-* | Specification only | TBD | TBD | NOT STARTED |
| DASH-* / API-* / DB-* | Specifications only | TBD | Documentation only | NOT STARTED |
| SEC-* | Policy documented; technical controls not implemented | TBD | Documentation only | IN PROGRESS |

A requirement may be marked TESTED only after its test has run successfully and evidence is recorded. Hardware inventory unit tests use mocked command output; they do not prove a physical GPU or runtime is available.