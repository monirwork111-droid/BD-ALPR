# Environment Intelligence Engine — Initial Contract

## First increment
The initial implementation is read-only and dependency-light. It reports OS name/release, machine architecture, processor label, logical CPU count, and best-effort physical memory.

## Safety constraints
- Do not install packages, alter drivers, change system settings, or request elevated permissions during inspection.
- Unknown measurements must be null/unknown, never guessed.
- GPU detection, free disk, driver/runtime compatibility, and capability scoring are later increments.
- The output is diagnostic information, not a claim that a given AI model can run on the host.

## Implementation
- Python package: `src/bdalpr/environment/system_info.py`
- Tests: `tests/test_system_info.py`
- CI: `.github/workflows/ci.yml`
