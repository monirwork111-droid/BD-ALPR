# BD-ALPR Autonomous Learning AI — Master Project Blueprint

**Document status:** Product/engineering target specification  
**Implementation status:** This document describes intended behavior; it does not certify that every feature is implemented.  
**Primary release target:** Windows 10/11 x64 desktop EXE + MSI  
**Primary domain:** Bangladesh vehicle and registration-plate recognition

## 1. Product definition

BD-ALPR is a modular, inspectable ALPR platform. It accepts still images, video files and (when camera support is implemented) live camera streams; detects and tracks vehicles; locates and rectifies registration plates; evaluates image quality; recognizes Bengali letters and digits through separate OCR modules; validates candidate formats against versioned Bangladesh rules; combines observations over time; and produces an evidence-backed decision.

It is more than an OCR screen. The complete product also includes dataset ingestion and annotation, independent model training, evaluation, human review, controlled model promotion, model/package management, reporting, security, audit, backup and recovery.

A prediction is not proof of legal registration, ownership or vehicle identity. Bangladesh format validation checks syntax/catalogue rules only unless a separately authorized BRTA integration is implemented.

## 2. Product principles and non-goals

### Principles
- Every AI stage has a stable identity, versioned contract and independently inspectable result.
- Missing or untrained modules report `not_implemented`; dependent stages are blocked rather than fabricated.
- Preserve original media and provenance; derived crops/frames retain source hashes and lineage.
- Confidence is calibrated from evaluation data, not invented from model output.
- Quality failures, conflicting OCR, unsupported plate layouts and uncertain decisions go to review.
- Only verified, rights-cleared labels enter supervised training.
- Candidate models are evaluated independently before approval and deployment.
- Imports are bounded, integrity-checked and fail closed.
- Tests and acceptance evidence determine completion; documentation checkboxes alone do not.

### Non-goals unless separately approved
- Proving vehicle ownership or current BRTA registration.
- Automatically treating enhancement output as ground truth.
- Training from unverified predictions.
- Executing arbitrary code from model or dataset packages.
- Claiming accuracy, speed or production readiness without representative independent evaluation.

## 3. System context and architecture

The product is organized into these cooperating layers:

1. **Presentation:** desktop shell, 16 product pages, dialogs, notifications and accessibility.
2. **Application services:** job lifecycle, media intake, orchestration, configuration, identity and reporting.
3. **Pipeline:** dependency-aware execution of the 14 stages with cancellation, time/resource limits and persisted evidence.
4. **Inference/runtime:** model manifests, adapters, CPU/GPU provider verification, model loading and runtime fallback.
5. **Learning:** datasets, annotations, splits, training jobs, checkpoints, evaluation and experiment tracking.
6. **Governance:** human review, license evidence, publisher trust, approvals, model promotion and rollback.
7. **Persistence:** PostgreSQL metadata plus managed file/object storage for media, datasets and model artifacts.
8. **Operations/security:** audit, logs, diagnostics, backup, restore, update and installer lifecycle.

### Logical data flow

```mermaid
flowchart TD
  A[Image / Video / Camera] --> B[Validated Media Intake]
  B --> C[Asset Store + Provenance]
  C --> D[Recognition Job]
  D --> E[Pipeline Orchestrator]
  E --> F[Vehicle Detection]
  F --> G[Vehicle Tracking]
  G --> H[Plate Detection]
  H --> I[Corner Detection]
  I --> J[Rectification]
  J --> K[Image Quality]
  K --> L[Enhancement if justified]
  L --> M[Character Detection]
  M --> N[Bangla OCR]
  M --> O[Digit OCR]
  N --> P[OCR Fusion]
  O --> P
  P --> Q[Bangladesh Rule Validation]
  Q --> R[Temporal Recognition]
  R --> S[Final Decision]
  S --> T[Persist Result + Evidence]
  T --> U{Review required?}
  U -->|Yes| V[Human Review]
  U -->|No| W[Accepted / Rejected / Partial]
  V --> X[Verified Annotation]
  X --> Y[Dataset Version]
  Y --> Z[Training + Evaluation]
  Z --> AA[Approved Model Registry]
  AA --> E
```

Temporal recognition is meaningful for video/live tracks. For a single still image it must explicitly report not applicable/skipped with a reason, not pretend to have multi-frame evidence.

## 4. Fourteen AI modules

All modules implement a common execution contract: module ID, input schema/version, output schema/version, model ID/version, status, confidence/quality where applicable, metrics, processing duration, warnings, errors, provenance and reproducibility metadata. Visual evidence uses normalized coordinates tied to a registered image asset and verified SHA-256.

| # | Module | Responsibility | Required output/evidence |
|---|---|---|---|
| 01 | Vehicle Detection | Detect vehicle objects/classes in frames | boxes, class, confidence, model/runtime |
| 02 | Vehicle Tracking | Associate detections across frames | track IDs, frame associations, lifecycle, confidence |
| 03 | Plate Detection | Find plates within vehicle/frame regions | plate boxes/crops, parent vehicle/track, confidence |
| 04 | Plate Corner Detection | Locate four plate corners | ordered keypoints, geometry confidence, invalid-corner warnings |
| 05 | Plate Rectification | Correct perspective/rotation | rectified image, transform metadata, geometry quality |
| 06 | Image Quality | Assess blur, focus, brightness, contrast, noise, glare, resolution and occlusion | per-factor metrics, overall quality, suitability |
| 07 | Image Enhancement | Improve visibility without inventing characters | enhanced image, method, before/after metrics, warnings |
| 08 | Character Detection | Locate characters and line/layout positions | boxes, reading order, line grouping, confidence |
| 09 | Bangla OCR | Recognize Bengali letters/symbols | character sequence, alternatives, per-character confidence |
| 10 | Digit OCR | Recognize Bengali/Western numerals | normalized and original forms, alternatives, confidence |
| 11 | OCR Fusion | Align and combine separate OCR candidates | ranked candidates, disagreements, fusion evidence |
| 12 | Bangladesh Plate Validation | Check configurable registration syntax/catalogues | rule-set version, matched rules, unsupported/unknown reasons |
| 13 | Temporal Recognition | Combine observations from one track | frame candidates, consensus, consistency and uncertainty |
| 14 | Final Decision Engine | Apply policy across all evidence | accepted/need-review/rejected/failed/partial with reasons |

### Module-specific constraints
- Vehicle track IDs identify a track within a processing session, not a person or permanent vehicle.
- Corner ordering and normalized geometry must be validated before rectification.
- Enhancement must preserve the original and disclose transformations; it must not silently replace source evidence.
- OCR outputs retain alternatives and per-character uncertainty.
- Fusion must not hide disagreement by averaging incompatible strings.
- Plate validation is versioned and conservative. Unknown areas/classes, historical/special layouts and unsupported formats route to review.
- Final decision policy is configurable, versioned and auditable. A 95% threshold is a policy target only after calibration; it is not a claimed achieved accuracy.

## 5. Recognition workflows

### Still image
1. Validate file signature, size, dimensions and decode limits.
2. Store original media with SHA-256 and provenance.
3. Create job and run vehicle detection.
4. Detect plate, corners and rectify.
5. Measure quality; optionally create a separately stored enhanced derivative.
6. Detect characters and run Bangla and digit OCR independently.
7. Fuse candidates and validate Bangladesh format.
8. Mark temporal stage not applicable.
9. Apply final decision policy and persist every stage.
10. Route uncertain/unsupported cases to human review.

### Video
1. Validate container/codec and bounded decode resources.
2. Sample frames using recorded deterministic configuration and timestamps where available.
3. Persist derived frames with source-video provenance and content hashes.
4. Detect vehicles and associate detections into tracks.
5. Run plate recognition on suitable observations for each track.
6. Compare frame-level OCR and quality through temporal recognition.
7. Produce one or more track-level decisions with supporting frame evidence.
8. Persist track, frame, stage and decision history.

### Live camera
Use the same video pipeline with camera lifecycle management, buffering, backpressure, reconnect behavior, privacy/retention settings and explicit camera permission/configuration. Live camera capability is not complete until tested with supported physical devices.

### Failure semantics
Canonical stage statuses: `success`, `partial`, `failed`, `skipped`, `not_implemented`, `blocked`. Every non-success status carries a reason. A dependency failure blocks downstream stages. No fake boxes, OCR strings, confidence values or overlays are permitted.

## 6. Dataset and annotation lifecycle

Dataset sources must record provenance, consent/authority, license, permitted purposes, retention and redistribution restrictions. Never commit private camera footage, credentials, signing keys or private model weights to source control.

Dataset workflow:
1. Import media/archives through bounded safe extraction.
2. Validate type, decode, size, hash and manifest.
3. Deduplicate and identify corrupted/near-duplicate records.
4. Annotate vehicles, tracks, plates, corners, characters, transcription, layout and quality.
5. Verify annotations and preserve annotation history.
6. Group split by vehicle/video/camera/location where applicable to prevent leakage.
7. Create immutable dataset versions and manifests.
8. Produce class balance, quality, rights and split reports.
9. Export only when license/consent permits.

Annotation types include vehicle boxes/classes, track identity within clip, plate boxes, four corners, character boxes, line order, Bengali symbols, digit labels, complete transcription, layout, blur/occlusion and quality labels.

## 7. Training, evaluation and controlled learning

Each module owns its model configuration, dataset version, training state, checkpoints, logs, metrics and evaluation history.

A training experiment records:
- experiment/model/module IDs;
- dataset and annotation versions;
- split manifest and leakage checks;
- code/dependency/runtime versions;
- hyperparameters, random seed and compute provider;
- checkpoints and training logs;
- evaluation report and artifact hashes;
- reviewer/approver and promotion decision.

Learning cycle:
1. Collect recognition candidates and uncertainty signals.
2. Route eligible cases to review.
3. Record Approve, Correct, Reject or Need Review with reviewer identity.
4. Preserve original prediction and corrected label.
5. Admit only verified, rights-cleared labels to a dataset version.
6. Train a candidate in a bounded, cancellable job.
7. Evaluate on independent held-out data and regression suites.
8. Compare candidate against active model on accuracy, false accepts, false rejects, latency and resource use.
9. Require authorized approval.
10. Deploy in a controlled manner, monitor and retain rollback target.

Predictions must never automatically become ground truth. Drift signals can request review/retraining but cannot bypass evaluation or approval.

## 8. Model Hub and registry

Model packages require a strict manifest, module/architecture/runtime contract, preprocessing and label-map declaration, artifact sizes and SHA-256 hashes, training/evaluation provenance, publisher identity/signature and legal license evidence.

Import sequence:
1. Quarantine package.
2. Enforce archive size, file count, path, symlink and compression-ratio limits.
3. Reject undeclared files and unsafe paths.
4. Verify hashes and trusted publisher signature.
5. Validate schema, architecture, tensor I/O and runtime compatibility.
6. Review legal rights separately from cryptographic signature.
7. Evaluate in a restricted test path.
8. Register immutable version.
9. Require approval before activation.
10. Keep activation history and verified rollback.

A valid signature proves integrity/authorized signing-key possession, not legal redistribution rights, accuracy or safety. Do not execute arbitrary package scripts.

## 9. Desktop application — 16 pages

1. **Overview Dashboard:** system/job/model summary, recent activity and health.
2. **Live Recognition:** configured camera streams, tracks and live evidence.
3. **Image Recognition:** single/batch upload and result inspection.
4. **Video Recognition:** video upload, sampling, track and temporal results.
5. **AI Pipeline:** 14 stages, state, model version, metrics, timing and evidence viewer.
6. **Dataset Manager:** import, search, version, validate and export.
7. **Annotation Studio:** image/frame labeling and review tools.
8. **Training Center:** queue, configure, pause/resume/cancel, checkpoints and logs.
9. **Human Review:** review queue and four review decisions.
10. **Autonomous Learning:** verified data, candidate runs, gates and promotion.
11. **Model Hub:** package import/export, trust and license evidence.
12. **Model Registry:** versions, compatibility, activation, history and rollback.
13. **Analytics & Reports:** measured accuracy, error classes, latency and exports.
14. **Diagnostics & System Health:** CPU/RAM/GPU/disk, database, runtime and services.
15. **Logs & Audit:** searchable operational, security, review and model history.
16. **Settings & Administration:** users/roles, paths, cameras, thresholds, retention, backup and updates.

Pages must show explicit readiness/disabled states for unfinished features. Long-running work runs in background workers and exposes progress/cancellation.

## 10. Application services and APIs

Core services: media intake, asset/provenance, job management, pipeline orchestration, inference/runtime, model loading, dataset, annotation, training, evaluation, review, learning governance, model registry, reporting, audit, backup, diagnostics and configuration.

Versioned API groups may include:
- `/api/v1/health`
- `/api/v1/assets`
- `/api/v1/jobs`
- `/api/v1/recognition`
- `/api/v1/runs`
- `/api/v1/pipeline`
- `/api/v1/datasets`
- `/api/v1/annotations`
- `/api/v1/training`
- `/api/v1/reviews`
- `/api/v1/models`
- `/api/v1/reports`

All write endpoints require authentication, authorization, input validation, bounded payloads, rate/resource limits and audit events. A shared local bearer token is not a substitute for real per-user identity and RBAC.

## 11. Data and storage

PostgreSQL stores structured metadata and relationships. Managed filesystem/object storage stores large original media, derived frames/crops, datasets, annotations exports, checkpoints, model packages and backups.

Core entities: users/roles, assets, provenance links, jobs, frames, vehicles, tracks, plates, stage runs, recognition candidates, decisions, datasets, dataset versions, annotations, experiments, checkpoints, evaluation reports, models, model versions, publisher trust, license evidence, deployments, reviews, audit events and backups.

Use migrations, foreign keys, transactions, bounded JSON payloads, unique constraints, retention policies and integrity checks. Do not store large binary media in ordinary metadata rows.

## 12. Security, privacy and reliability

- Secure file handling and path traversal/symlink protection.
- Hash and signature verification for artifacts.
- Separate publisher trust from legal license approval.
- Role-based access and least privilege.
- Secret storage/rotation; never log credentials.
- Audit user, review, dataset and model lifecycle actions.
- Configurable media retention and privacy controls.
- Bounded decode, image pixels, archive extraction, memory, workers and timeouts.
- Graceful shutdown, cancellation, crash recovery and idempotent jobs.
- Encrypted backups where supported, integrity verification and tested restore.
- Dependency and package vulnerability checks.
- No untrusted model code execution.

## 13. Compute and performance

Detect hardware separately from runtime compatibility. Select CUDA/ROCm/MPS/Intel/CPU only after actual provider initialization and a test inference; fall back safely and record why. Adapt batch size/workers/precision under explicit resource limits.

Measure per-module latency and resource use, plus end-to-end p50/p95, throughput, memory, CPU/GPU utilization and queue wait. Performance targets must be defined from supported hardware and measured; do not invent benchmark claims.

## 14. Evaluation and acceptance

Required metrics:
- vehicle/plate detection precision, recall and mAP;
- tracking IDF1/HOTA or an agreed tracking metric;
- corner localization error;
- quality classifier metrics;
- character detection precision/recall;
- Bengali and digit character accuracy/CER;
- full-plate exact match;
- false auto-accept and false reject rates;
- review rate;
- end-to-end latency and resource use.

Use licensed representative Bangladesh data with independent group-level splits. Prevent vehicle/video/camera/location leakage. Include day/night, angle, distance, motion blur, rain, glare, occlusion, plate wear, two-line plates and supported historical/special formats. Report sample counts, confidence intervals and limitations.

Test levels: unit, module contract, integration, end-to-end, security, performance, migration, packaging, install lifecycle and clean-machine acceptance.

## 15. Backup and recovery

Back up database, configuration, audit history, datasets, annotations, model registry/artifacts and media according to policy. Verify checksums and manifests. Test restoration to a clean environment, including database migrations and model pointer consistency. A backup is not accepted merely because a file exists.

## 16. Packaging and platform strategy

First release: Windows 10/11 x64 EXE and MSI, same application payload, install/launch/repair/upgrade/rollback/uninstall, user-data preservation, checksums and release notes. Native clean-machine acceptance is required on both Windows 10 and Windows 11. Sign only with an authorized certificate.

Future DEB/RPM/AppImage, macOS, Docker/server, web and mobile packaging are deferred until Windows-first product acceptance. Keep business logic platform-neutral.

## 17. Sixteen-phase delivery plan

The delivery plan retains the established 16-phase sequence:

1. Repository, CI and Windows delivery foundation.
2. Core architecture and AI pipeline.
3. Vehicle Detection AI.
4. Vehicle Tracking AI.
5. Plate Detection AI.
6. Plate Corner Detection and Rectification.
7. Image Quality and Enhancement.
8. Character Detection.
9. Bangla OCR and Digit OCR.
10. OCR Fusion, Bangladesh Validation, Temporal Recognition and Final Decision.
11. Dataset Manager and Training Center.
12. Human Review and Controlled Autonomous Learning.
13. Universal Model Hub and Model Registry.
14. Complete 16-page Desktop Application.
15. Live Recognition, API, Security, Backup and Recovery.
16. Final Windows EXE/MSI Release and acceptance.

The current repository roadmap may group work into higher-level headings. These 16 delivery phases remain the detailed execution sequence; do not silently discard or reorder established requirements.

### Phase exit gate
A phase is complete only when implementation exists, tests pass on relevant targets, integration works, security checks pass, documentation and traceability are updated, commits are present, and acceptance evidence is recorded. External dependencies (licensed data, physical cameras, Windows clean machines, signing certificate) must be named explicitly; they must not be marked complete by assumption.

## 18. Repository continuity contract

Keep these records synchronized:
- `README.md`: user-facing overview and setup.
- `docs/MASTER_PROJECT_BLUEPRINT.md`: full product target and architecture.
- `docs/PROJECT_STATE.md`: verified current implementation and blockers.
- `docs/ROADMAP.md`: ordered phases and checklists.
- `REQUIREMENTS.md` / `docs/REQUIREMENTS.md`: requirement register.
- `docs/REQUIREMENT_TRACEABILITY.md`: requirement → implementation → test → evidence → status.
- `CHANGELOG.md`: dated changes.

For every task record: scope, changed paths, tests run and exact results, CI run/runner evidence, commit/PR, remaining risks and next step. Never infer a test pass from a runnerless workflow. Never label an untrained model as production AI.
