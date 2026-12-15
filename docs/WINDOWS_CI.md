# Windows CI

The Windows-first source verification workflow is `.github/workflows/windows-ci.yml`.

It runs on `windows-2022` with Python x64 and does not install drivers, services, databases, firewall rules or security components. It:

1. Runs the eight-case read-only Windows 10/11 x64 acceptance-policy self-test.
2. Installs the repository test dependencies.
3. Runs the full Python test suite.
4. Runs Ruff.
5. Uploads read-only probe, Python-version and commit diagnostics even when an earlier step fails.

A successful run is evidence for the exact commit tested by GitHub Actions. A run that fails before runner allocation, or has no step logs, is not evidence of source failure or success. Native Windows 10/11 clean-machine acceptance remains separate.