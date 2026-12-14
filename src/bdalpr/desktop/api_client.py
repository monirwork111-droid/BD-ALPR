"""Authenticated client for the loopback BD-ALPR workflow API."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit
from uuid import uuid4

import httpx

from bdalpr.backend.auth import resolve_api_token


class LocalApiError(RuntimeError):
    """Raised when the local workflow API cannot complete a request."""


def _validate_base_url(base_url: str) -> str:
    value = base_url.strip().rstrip("/")
    parsed = urlsplit(value)
    if (
        parsed.scheme not in {"http", "https"}
        or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
    ):
        raise ValueError("The BD-ALPR API must use a loopback URL such as http://127.0.0.1:8765.")
    return value


def _chunks(source, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
    while True:
        chunk = source.read(chunk_size)
        if not chunk:
            return
        yield chunk


class LocalApiClient:
    """Small synchronous API client; callers should run it outside the Qt UI thread."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8765",
        token: str | None = None,
        *,
        timeout_seconds: float = 60.0,
    ) -> None:
        self.base_url = _validate_base_url(base_url)
        self.token = token if token is not None else resolve_api_token()
        if len(self.token) < 32:
            raise ValueError("The local API bearer token must contain at least 32 characters.")
        self.timeout_seconds = timeout_seconds

    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def _request(self, method: str, path: str, *, payload=None) -> dict:
        try:
            response = httpx.request(
                method,
                f"{self.base_url}{path}",
                headers=self._headers,
                json=payload,
                timeout=self.timeout_seconds,
                trust_env=False,
            )
        except httpx.HTTPError as exc:
            raise LocalApiError(f"Cannot reach the local BD-ALPR API: {exc}") from exc
        if response.is_error:
            try:
                detail = response.json().get("detail", response.text)
            except (ValueError, AttributeError):
                detail = response.text
            raise LocalApiError(f"Local API returned HTTP {response.status_code}: {detail}")
        try:
            result = response.json()
        except ValueError as exc:
            raise LocalApiError("The local API returned an invalid JSON response.") from exc
        if not isinstance(result, dict):
            raise LocalApiError("The local API returned an unexpected response shape.")
        return result

    def upload_asset(self, source_path: str | Path) -> dict:
        path = Path(source_path)
        if not path.is_file():
            raise LocalApiError("The selected media file does not exist or is not a regular file.")
        suffix = path.suffix.lower()
        if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".avi"}:
            raise LocalApiError("Choose a supported image or video file (JPG, PNG, WebP, GIF, MP4 or AVI).")
        relative_path = f"desktop/{uuid4().hex}{suffix}"
        headers = {
            **self._headers,
            "Content-Type": "application/octet-stream",
            "Content-Length": str(path.stat().st_size),
        }
        try:
            with path.open("rb") as source:
                response = httpx.post(
                    f"{self.base_url}/api/v1/assets/upload",
                    params={"relative_path": relative_path},
                    headers=headers,
                    content=_chunks(source),
                    timeout=self.timeout_seconds,
                    trust_env=False,
                )
        except OSError as exc:
            raise LocalApiError(f"Cannot read the selected media file: {exc}") from exc
        except httpx.HTTPError as exc:
            raise LocalApiError(f"Media upload failed: {exc}") from exc
        if response.is_error:
            try:
                detail = response.json().get("detail", response.text)
            except (ValueError, AttributeError):
                detail = response.text
            raise LocalApiError(f"Media upload failed (HTTP {response.status_code}): {detail}")
        try:
            result = response.json()
        except ValueError as exc:
            raise LocalApiError("The upload endpoint returned invalid JSON.") from exc
        if not isinstance(result, dict) or not result.get("id"):
            raise LocalApiError("The upload endpoint returned no registered asset ID.")
        return result

    def get_asset_content(self, asset_id: str) -> bytes:
        """Fetch a registered image asset through the authenticated loopback API."""
        try:
            response = httpx.get(
                f"{self.base_url}/api/v1/assets/{quote(asset_id, safe='')}/content",
                headers=self._headers,
                timeout=self.timeout_seconds,
                trust_env=False,
            )
        except httpx.HTTPError as exc:
            raise LocalApiError(f"Cannot retrieve the local image asset: {exc}") from exc
        if response.is_error:
            try:
                detail = response.json().get("detail", response.text)
            except (ValueError, AttributeError):
                detail = response.text
            raise LocalApiError(
                f"Image preview failed (HTTP {response.status_code}): {detail}"
            )
        if not response.headers.get("content-type", "").lower().startswith("image/"):
            raise LocalApiError("The asset preview endpoint did not return an image.")
        return response.content

    def sample_video_frames(
        self,
        asset_id: str,
        *,
        frame_stride: int = 30,
        max_decoded_frames: int = 900,
        max_sampled_frames: int = 30,
    ) -> dict:
        """Request bounded frame sampling for a previously uploaded video asset."""
        for name, value, maximum in (
            ("frame_stride", frame_stride, 10000),
            ("max_decoded_frames", max_decoded_frames, 10000),
            ("max_sampled_frames", max_sampled_frames, 100),
        ):
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError(f"{name} must be between 1 and {maximum}.")
        if max_sampled_frames > max_decoded_frames:
            raise ValueError("max_sampled_frames cannot exceed max_decoded_frames.")
        query = urlencode(
            {
                "frame_stride": frame_stride,
                "max_decoded_frames": max_decoded_frames,
                "max_sampled_frames": max_sampled_frames,
            }
        )
        return self._request(
            "POST",
            f"/api/v1/assets/{quote(asset_id, safe='')}/sample-frames?{query}",
        )

    def process_video_frames(self, source_path: str | Path) -> dict:
        """Upload a video then persist its bounded sampled frames."""
        asset = self.upload_asset(source_path)
        if asset.get("media_type") not in {"video/mp4", "video/x-msvideo"}:
            raise LocalApiError("Choose an AVI or MP4 video to sample frames.")
        result = self.sample_video_frames(asset["id"])
        result["source_asset"] = asset
        return result

    def create_run(self, asset_id: str) -> dict:
        return self._request(
            "POST",
            "/api/v1/runs",
            payload={"asset_id": asset_id, "pipeline_version": "bdalpr-pipeline-v1", "metadata": {"source": "desktop"}},
        )

    def execute_run(self, run_id: str) -> dict:
        return self._request("POST", f"/api/v1/runs/{quote(run_id, safe='')}/execute")

    def get_run(self, run_id: str) -> dict:
        return self._request("GET", f"/api/v1/runs/{quote(run_id, safe='')}")

    def list_runs(self, limit: int = 50) -> dict:
        bounded_limit = max(1, min(int(limit), 500))
        return self._request("GET", f"/api/v1/runs?limit={bounded_limit}")

    def process_media(self, source_path: str | Path) -> dict:
        asset = self.upload_asset(source_path)
        run = self.create_run(asset["id"])
        self.execute_run(run["id"])
        return self.get_run(run["id"])


    def upload_model_package(self, source_path: str | Path) -> dict:
        """Stream a ZIP model package to the authenticated local API."""
        path = Path(source_path)
        if path.is_symlink() or not path.is_file() or path.suffix.lower() != ".zip":
            raise LocalApiError("Choose a regular ZIP model package file.")
        size = path.stat().st_size
        if size <= 0 or size > 4 * 1024**3:
            raise LocalApiError("Model package ZIP must be between 1 byte and 4 GiB.")
        headers = {
            **self._headers,
            "Content-Type": "application/zip",
            "Content-Length": str(size),
        }
        try:
            with path.open("rb") as source:
                response = httpx.post(
                    f"{self.base_url}/api/v1/models/import",
                    headers=headers,
                    content=_chunks(source),
                    timeout=self.timeout_seconds,
                    trust_env=False,
                )
        except OSError as exc:
            raise LocalApiError(f"Cannot read the selected model package: {exc}") from exc
        except httpx.HTTPError as exc:
            raise LocalApiError(f"Model package upload failed: {exc}") from exc
        if response.is_error:
            try:
                detail = response.json().get("detail", response.text)
            except (ValueError, AttributeError):
                detail = response.text
            raise LocalApiError(f"Model package import failed (HTTP {response.status_code}): {detail}")
        try:
            result = response.json()
        except ValueError as exc:
            raise LocalApiError("Model import endpoint returned invalid JSON.") from exc
        if not isinstance(result, dict) or not result.get("package_id") or not result.get("version"):
            raise LocalApiError("Model import endpoint returned an unexpected response.")
        return result

    def inspect_publisher_key(self, publisher_id: str, public_key_pem: bytes) -> dict:
        """Inspect an Ed25519 PEM fingerprint without trusting or persisting it."""
        if not 1 <= len(public_key_pem) <= 16 * 1024:
            raise LocalApiError("Publisher public key must be between 1 byte and 16 KiB.")
        try:
            pem_text = public_key_pem.decode("ascii")
        except UnicodeDecodeError as exc:
            raise LocalApiError("Publisher public key must be ASCII PEM text.") from exc
        return self._request(
            "POST",
            "/api/v1/models/publishers/inspect",
            payload={"publisher_id": publisher_id, "public_key_pem": pem_text},
        )

    def trust_publisher_key(
        self,
        publisher_id: str,
        public_key_pem: bytes,
        expected_key_id: str,
    ) -> dict:
        """Trust a publisher key only after the UI confirms its out-of-band fingerprint."""
        if not 1 <= len(public_key_pem) <= 16 * 1024:
            raise LocalApiError("Publisher public key must be between 1 byte and 16 KiB.")
        try:
            pem_text = public_key_pem.decode("ascii")
        except UnicodeDecodeError as exc:
            raise LocalApiError("Publisher public key must be ASCII PEM text.") from exc
        return self._request(
            "POST",
            "/api/v1/models/publishers/trust",
            payload={
                "publisher_id": publisher_id,
                "public_key_pem": pem_text,
                "expected_key_id": expected_key_id,
                "confirmed": True,
            },
        )

    def list_model_versions(self, package_id: str) -> dict:
        """List hash-verified versions for a model package."""
        return self._request("GET", f"/api/v1/models/{quote(package_id, safe='')}/versions")

    def upload_model_license_evidence(self, package_id: str, version: str, source_path: str | Path) -> dict:
        """Upload a bounded license document; the server computes and returns its digest."""
        path = Path(source_path)
        if path.is_symlink() or not path.is_file():
            raise LocalApiError("Choose a regular license evidence document.")
        media_types = {
            ".pdf": "application/pdf",
            ".txt": "text/plain",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
        }
        media_type = media_types.get(path.suffix.lower())
        size = path.stat().st_size
        if media_type is None:
            raise LocalApiError("License evidence must be PDF, UTF-8 TXT, PNG or JPEG.")
        if size <= 0 or size > 25 * 1024 * 1024:
            raise LocalApiError("License evidence must be between 1 byte and 25 MiB.")
        headers = {
            **self._headers,
            "Content-Type": media_type,
            "Content-Length": str(size),
        }
        url = (
            f"{self.base_url}/api/v1/models/{quote(package_id, safe='')}/"
            f"{quote(version, safe='')}/license-evidence/document"
        )
        try:
            with path.open("rb") as source:
                response = httpx.post(
                    url,
                    headers=headers,
                    content=_chunks(source),
                    timeout=self.timeout_seconds,
                    trust_env=False,
                )
        except OSError as exc:
            raise LocalApiError(f"Cannot read the selected license evidence: {exc}") from exc
        except httpx.HTTPError as exc:
            raise LocalApiError(f"License evidence upload failed: {exc}") from exc
        if response.is_error:
            try:
                detail = response.json().get("detail", response.text)
            except (ValueError, AttributeError):
                detail = response.text
            raise LocalApiError(f"License evidence upload failed (HTTP {response.status_code}): {detail}")
        try:
            result = response.json()
        except ValueError as exc:
            raise LocalApiError("License evidence endpoint returned invalid JSON.") from exc
        if not isinstance(result, dict) or not result.get("evidence_sha256") or not result.get("evidence_reference"):
            raise LocalApiError("License evidence endpoint returned an unexpected response.")
        return result

    def submit_model_license_evidence(self, package_id: str, version: str, evidence: dict) -> dict:
        """Submit version-specific license declarations and an evidence reference."""
        return self._request(
            "POST",
            f"/api/v1/models/{quote(package_id, safe='')}/{quote(version, safe='')}/license-evidence",
            payload=evidence,
        )

    def get_model_license_review(self, package_id: str, version: str) -> dict:
        return self._request(
            "GET",
            f"/api/v1/models/{quote(package_id, safe='')}/{quote(version, safe='')}/license-review",
        )

    def decide_model_license_review(
        self, package_id: str, version: str, *, decision: str, reviewer_id: str, comment: str
    ) -> dict:
        return self._request(
            "POST",
            f"/api/v1/models/{quote(package_id, safe='')}/{quote(version, safe='')}/license-review",
            payload={"decision": decision, "reviewer_id": reviewer_id, "comment": comment},
        )

    def activate_model_version(self, package_id: str, version: str) -> dict:
        """Activate a verified package version without implying inference hot-swap."""
        return self._request("POST", f"/api/v1/models/{quote(package_id, safe='')}/activate", payload={"version": version})

    def rollback_model_version(self, package_id: str) -> dict:
        """Roll back the active model package version pointer."""
        return self._request("POST", f"/api/v1/models/{quote(package_id, safe='')}/rollback")
