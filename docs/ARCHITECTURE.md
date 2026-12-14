# Architecture

## High-level layers
1. Cross-platform desktop/installer and environment intelligence.
2. Adaptive compute and universal AI runtime.
3. Model/dataset package hub and registry.
4. BD-ALPR pipeline of 14 independent modules.
5. FastAPI service layer and asynchronous job orchestration.
6. React dashboard for evidence, review, training, and analytics.
7. PostgreSQL structured metadata plus filesystem/object storage for media and artifacts.
8. Audit, security, backup, monitoring, and recovery.

## Design principles
- Modular contracts; each AI module owns its model/configuration/evaluation/version history.
- Preserve source image/video and immutable processing evidence.
- Explicit uncertainty propagation; never fabricate success.
- Human-approved corrections only for supervised learning.
- Reproducible manifests and versioned artifacts.
- Least privilege, secret isolation, integrity validation, and recoverable operations.

## Provisional stack
Python, PyTorch, OpenCV, FastAPI, PostgreSQL, React, ONNX Runtime, Safetensors, Docker. Candidate model families are provisional and must be benchmarked and license-checked before adoption.

## Deployment
Develop and validate on a Linux server/cloud runtime; operate and review from iPhone through secure browser, SSH, and GitHub. iPhone is the control interface, not the primary GPU training host.
