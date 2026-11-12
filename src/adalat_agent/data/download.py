"""Unsigned public-S3 downloads with checksummed local reuse and an audit log.

Only requested objects are fetched. A cached object is never silently refreshed:
rebuilding from the same bytes is more important than getting the newest bucket.
"""

import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from threading import Lock
from urllib.parse import quote

import httpx

from adalat_agent.data.io import json_text, sha256_file


class Downloader:
    def __init__(
        self,
        root: Path,
        raw_dir: Path,
        manifest: Path,
        bucket: str,
        region: str,
        *,
        offline: bool = False,
        client: httpx.Client | None = None,
        max_bytes: int = 64 * 1024 * 1024,
    ) -> None:
        self.root = root.resolve()
        self.raw_dir = (self.root / raw_dir).resolve()
        self.manifest = (self.root / manifest).resolve()
        if not self.raw_dir.is_relative_to(self.root) or not self.manifest.is_relative_to(
            self.root
        ):
            raise ValueError("Raw directory and manifest must remain inside the project")
        self.base_url = f"https://{bucket}.s3.{region}.amazonaws.com"
        self.offline = offline
        self.max_bytes = max_bytes
        self._manifest_lock = Lock()
        self._owns_client = client is None
        self.client = client or httpx.Client(timeout=60, follow_redirects=False)
        self.records: dict[str, dict] = {}
        if self.manifest.exists():
            with self.manifest.open(encoding="utf-8") as handle:
                for line in handle:
                    record = json.loads(line)
                    self.records[record["key"]] = record

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self._owns_client:
            self.client.close()

    def fetch(self, key: str, role: str, *, expected_sha256: str | None = None) -> Path:
        parts = PurePosixPath(key)
        if parts.is_absolute() or ".." in parts.parts or "\\" in key or not key:
            raise ValueError(f"Unsafe S3 key: {key!r}")
        path = self.raw_dir / key
        if not path.resolve().is_relative_to(self.root):
            raise ValueError("Download path must remain inside the project")
        existing = self.records.get(key)
        if existing and expected_sha256 and existing["sha256"] != expected_sha256:
            raise ValueError(f"Local manifest disagrees with frozen source checksum: {key}")
        if path.exists():
            if existing is None or sha256_file(path) != existing["sha256"]:
                raise ValueError(f"Cached object has missing provenance or changed bytes: {key}")
            return path
        if self.offline:
            raise FileNotFoundError(f"Offline cache does not contain {key}")

        # Small bounded retries cover throttling, transient server errors, and
        # interrupted streams. Permanent HTTP failures (including 404) surface.
        for attempt in range(3):
            try:
                return self._download(key, role, path, existing, expected_sha256)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code not in (429, 500, 502, 503, 504):
                    raise
                if attempt == 2:
                    raise
            except httpx.TransportError:
                if attempt == 2:
                    raise
            time.sleep(2**attempt)
        raise RuntimeError("Unreachable retry state")

    def _download(
        self, key: str, role: str, path: Path, existing: dict | None, expected_sha256: str | None
    ) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".part")
        digest = hashlib.sha256()
        size = 0
        url = f"{self.base_url}/{quote(key, safe='/=')}"
        try:
            with self.client.stream("GET", url) as response:
                response.raise_for_status()
                with temporary.open("wb") as handle:
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > self.max_bytes:
                            raise ValueError(f"Object exceeds download safety limit: {key}")
                        digest.update(chunk)
                        handle.write(chunk)
                if existing and digest.hexdigest() != existing["sha256"]:
                    raise ValueError(f"Upstream object changed since recorded download: {key}")
                if expected_sha256 and digest.hexdigest() != expected_sha256:
                    raise ValueError(
                        f"Downloaded object does not match frozen source checksum: {key}"
                    )
                record = {
                    "key": key,
                    "url": url,
                    "role": role,
                    "accessed_at": datetime.now(UTC).isoformat(),
                    "sha256": digest.hexdigest(),
                    "bytes": size,
                    "etag": response.headers.get("etag"),
                    "version_id": response.headers.get("x-amz-version-id"),
                    "last_modified": response.headers.get("last-modified"),
                    "local_path": str(path.relative_to(self.root)),
                }
            self.manifest.parent.mkdir(parents=True, exist_ok=True)
            with self._manifest_lock, self.manifest.open("a", encoding="utf-8") as handle:
                handle.write(json_text(record) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            temporary.replace(path)
            self.records[key] = record
            return path
        finally:
            temporary.unlink(missing_ok=True)
