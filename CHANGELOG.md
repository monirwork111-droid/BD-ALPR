# Changelog

All notable project changes are recorded here. This project is under active development; entries do not imply a production release.

## 2026-12-14
- Prioritized Windows 10/11 x64 CI on windows-2022 and windows-2025.
- Inspected failed Windows CI run 49185683149: both runners reported 16 passed and 1 failed; the container marker test depended on POSIX Path string formatting.
- Isolated host path existence checks behind a helper and updated the container-probe test to mock that helper independently of the host OS.
- Corrected-head CI evidence is pending; no test pass is claimed for the fix yet.
