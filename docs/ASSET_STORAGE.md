# Managed Asset Storage and Ingestion

## Scope

`bdalpr.storage.AssetStore` stores immutable source media on disk. PostgreSQL stores metadata and a relative storage reference; binary content remains outside the database.

`AssetIngestionService` coordinates AssetStore with `BackendService.register_asset` as a filesystem/database saga. The authenticated raw-body endpoint `POST /api/v1/assets/upload?relative_path=...` exposes this workflow. `POST /api/v1/assets` remains a metadata-only endpoint.

## AssetStore behavior

- Accepts a binary file-like object or iterable of byte chunks.
- Streams in 1 MiB chunks and calculates SHA-256 while writing.
- Default maximum asset size is 2 GiB; callers may supply a stricter positive limit.
- Rejects empty files and non-bytes chunks.
- Normalizes and validates relative paths using the backend repository path policy.
- Rejects symlink storage roots, symlink parent directories and symlink targets.
- Writes to a same-directory temporary file, flushes and fsyncs it, then publishes using a no-overwrite hard link.
- Existing targets are never replaced. A failed write removes its temporary file.
- Reads verify path containment and reject symlink components; opening a missing file does not create the storage root.
- `remove_if_matches` removes a file only when its current SHA-256 matches the expected value; this is intended for safe compensation/reconciliation, not general user deletion.

## Ingestion saga

`AssetIngestionService.ingest_stream(relative_path, source, ...)`:
1. Requires a seekable binary stream and inspects the first 32 bytes.
2. Detects supported signatures: JPEG, PNG, GIF, WebP, AVI and MP4. Client MIME types are not trusted.
3. Fully verifies still-image data with Pillow, rejects decompression-bomb warnings and limits images to 50 million pixels.
4. Opens AVI/MP4 containers with PyAV, checks the decoder's container format against the detected signature, requires a video stream, decodes the first frame and enforces the same 50-million-pixel frame limit. Duration is recorded only when the decoder supplies a positive value.
5. Streams the source into AssetStore with SHA-256 and a maximum-size limit.
6. Registers the detected media type, hash, relative path, size and decoder-derived dimensions/duration/metadata through BackendService.
7. Asset metadata and its `asset.registered` audit event are committed in the same database transaction.

Filesystem and PostgreSQL cannot share one atomic transaction. If metadata registration fails, ingestion attempts hash-guarded file cleanup. If cleanup fails or the file hash changed, it raises `AssetIngestionError` containing the orphan's relative path and SHA-256 for manual reconciliation. No silent orphan deletion or unsafe overwrite is performed.

## Example

Use `AssetIngestionService(AssetStore(Path(<application data root> / "assets")), backend_service)`, then call `ingest_stream("camera-01/frame-0001.jpg", file_object)`. The result contains the database asset record and stored-file metadata.

## Read-only reconciliation

`AssetStore.scan()` inventories regular files, temporary `.part` files, symlink/unsafe paths and scan errors without creating a missing root or following links. `AssetReconciliationService.reconcile()` compares that inventory with database asset metadata and reports matching files, orphans, missing files, hash/size mismatches and scan warnings. It is strictly report-only: no files or database rows are modified or deleted.

The authenticated `GET /api/v1/assets/reconciliation?limit=100` endpoint exposes the report with a bounded result limit of 1–500. The report endpoint is read-only. Explicit cleanup is available through `POST /api/v1/assets/reconciliation/cleanup` and requires `approved: true`, a reason, an unregistered path and an exact SHA-256. Approval/completion/failure are audited. No scheduled or automatic deletion runs.

## Safety and limitations

- AssetStore uses a same-filesystem hard-link publication step; filesystems that do not support it fail closed.
- The root directory is application-owned. Restrict its Windows ACL to the application user and administrators.
- The 2 GiB limit is a technical ceiling, not a recommended upload size. Product-level per-camera limits and quotas remain to be defined.
- Decoder validation is not malware scanning and does not prove every frame in a video is decodable. Only the first video frame is decoded during ingestion; full-frame sampling, decode time/resource limits, codec allowlists and malware scanning remain production hardening tasks.
- The authenticated `POST /api/v1/assets/upload?relative_path=...` endpoint accepts a raw request body, checks Content-Length when present and enforces the actual streamed byte count (2 GiB default). It spools through an 8 MiB memory threshold, then runs ingestion off the event loop. The metadata-only `POST /api/v1/assets` route remains available.
- Client-supplied MIME type and dimensions are not accepted as verified metadata. Still images are decoder-verified; AVI/MP4 metadata is accepted only after container and first-frame validation. Remaining frames are not decoded during ingestion.
- `sample_video_frames()` provides deterministic zero-based frame-index sampling for AVI/MP4, with configurable stride, a hard decoded-frame count bound, a sampled-frame count bound, per-frame dimension checks, optional decoder timestamps, PNG encoding and SHA-256. It configures the selected PyAV video stream to use one decoder thread for predictable desktop resource use (this is not a hard codec-memory cap). It also enforces a cumulative encoded-PNG output budget (256 MiB by default) while the encoder writes, rather than checking only after a potentially large buffer has already been allocated. This bounds returned frame bytes, but does not bound codec-internal memory or decoder wall-clock time. The API and desktop Live Recognition flow can persist and preview sampled frames; retention is not yet wired.
- Scheduled orphan scans, hard decoder wall-clock and codec-internal memory limits, codec allowlists, malware scanning, automated artifact retention, model/dataset package storage and encrypted backup/restore remain outstanding. Explicit-approval cleanup is implemented. When cleanup fails, the API returns the orphan's relative path, SHA-256 and size for manual reconciliation.
- Run 49202199836 passed 145 tests, 3 optional skips and Ruff on Windows Server 2022/2025; upload, reconciliation, approved cleanup and token-store tests passed. PostgreSQL 16 integration and PySide6 GUI smoke passed.
- Native Windows 10/11 filesystem acceptance remains outstanding.

## Tests

- `tests/test_asset_store.py`: streaming round-trip, SHA-256, no-overwrite behavior, size limits, invalid streams, unsafe paths, missing-root reads, symlink rejection and hash-guarded cleanup.
- `tests/test_asset_ingestion.py`: still-image signature/decoder validation, unknown-type rejection, hash/metadata registration, database-conflict cleanup, orphan reporting when cleanup fails, and size-limit enforcement.
- `tests/test_video_ingestion.py`: AVI/MP4 container matching, first-frame decoding, duration/dimension metadata, empty streams, invalid frames, pixel limits and missing-decoder behavior.


## Derived video-frame persistence

`VideoFramePersistenceService` persists output from `sample_video_frames()` as ordinary immutable PNG media assets. It verifies the PNG bytes with the image decoder, checks the recorded dimensions and SHA-256, enforces a total derived-byte budget, and stores provenance metadata (`source_asset_id`, frame index and decoder timestamp) in the asset record. The original video is never modified.

Derived paths are content-addressed within the source-video namespace. Identical frame bytes share one immutable content-addressed stored asset, including when they occur in different source videos. The asset metadata maintains a deduplicated list of source-video IDs and individual derivation records (frame index, timestamp and sampling configuration). Repeated calls verify and reuse existing content instead of overwriting it.

Each frame's file and database registration use the existing filesystem/database compensation pattern and commit independently. A failure part-way through a batch can leave earlier frames registered; retrying the same batch is idempotent. A failed database registration triggers hash-guarded cleanup, and an unsafe/failed cleanup reports the orphan for manual reconciliation. This service is a storage-layer capability only: no API endpoint or desktop action invokes it yet, and automated retention/deletion is not provided.

Tests are committed in `tests/test_video_frame_persistence.py`; runner-backed CI verification is pending.
