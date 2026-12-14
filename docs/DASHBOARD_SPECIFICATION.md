# Dashboard Specification — 16 Pages

1. Home / Overall Status
2. Environment
3. AI Pipeline
4. Module Performance
5. Module Detail / View
6. Training Center
7. Learning Center
8. Human Review
9. Dataset Manager
10. Universal Model Hub
11. Model Registry
12. Autonomous Mode
13. Performance Analytics
14. System Diagnostics
15. Logs / Audit
16. Settings

Every module row in Module Performance must have a View action. View displays original/upstream image, processed image/overlay, prediction, confidence/quality, warnings/errors, processing time, model/version, and training/evaluation history.

Training controls: Start, Pause, Resume, Stop, queue, progress, checkpoints, logs.
Human review actions: Approve, Correct, Reject, Need Review.


## Current implementation note (2026-12-14)
The desktop shell includes an initial AI Pipeline page with 14 module rows, dependency display, explicit NOT IMPLEMENTED readiness and a View detail dialog for each module. This does not complete the 16-page dashboard; Live Recognition, Training, Learning, Human Review, Dataset Manager, Model Hub, analytics, user/role management, audit and settings workflows still require implementation and CI verification.
