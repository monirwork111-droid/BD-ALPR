# Managed Asset Storage

## Scope

The bdalpr.storage.AssetStore class is the first managed-file-storage primitive for immutable source media. It is separate from PostgreSQL: the database stores metadata and a relative storage reference; the binary stays on disk.

## Current behavior

- Accepts a binary file-like object or iterable of byte chunks.
- Streams in 1 MiB chunks and calculates SHA-256 while writing.
- Default maximum asset size is 2 GiB; callers may supply a stricter positive limit.
- Rejects empty files and non-bytes chunks.
- Normalizes and validates relative paths using the backend repository path policy.
- Rejects symlink storage roots, symlink parent directories and symlink targets.
- Writes to a same-directory temporary file, flushes and fsyncs it, then publishes using a no-overwrite hard link.
- Existing targets are never replaced. A failed write removes its temporary file.
- Reads verify path containment and reject symlink components; opening a missing file does not create the storage root.

## Example

Use AssetStore(Path(<application data root> / 'assets')), then call store_stream('camera-01/frame-0001.jpg', file_object). The returned record contains the canonical relative path, SHA-256 digest and byte size. Use open_asset(relative_path) to read a stored file.

## Safety and limitations

- The store does not overwrite an existing path. It uses a same-filesystem hard-link publication step; filesystems that do not support this operation fail closed.
- The root directory is an application-owned path. Restrict its Windows ACL to the application user and administrators.
- The default 2 GiB limit is a technical ceiling, not a recommended upload size. Product-level per-camera limits and quotas remain to be defined.
- File extension and client-provided MIME type are not proof of actual content type; content sniffing/decoding validation is not implemented.
- The store is not yet integrated with an authenticated upload endpoint or the database asset-registration transaction. A database failure after a successful file write may leave an orphan that a future reconciliation task must detect.
- Retention, deletion approvals, model/dataset package storage and encrypted backup/restore remain outstanding.
- Run 49198166372 passed AssetStore tests on Windows Server 2022 and 2025. Native Windows 10/11 filesystem acceptance remains outstanding; do not treat this module as production-accepted yet.

## Tests

tests/test_asset_store.py covers streaming round-trip, SHA-256, no-overwrite behavior, size limits, empty/invalid streams, unsafe paths, missing-root read behavior and symlink rejection where supported.