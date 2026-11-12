"""HTTP mocks exercise provenance, offline reuse, and failed-download cleanup."""

import hashlib
import json

import httpx
import pytest

from adalat_agent.data.download import Downloader


def downloader(tmp_path, handler, *, offline=False, max_bytes=1024):
    return Downloader(
        tmp_path,
        tmp_path / "raw",
        tmp_path / "manifest.jsonl",
        "synthetic-bucket",
        "ap-south-1",
        offline=offline,
        max_bytes=max_bytes,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_download_is_hashed_and_reused_offline(tmp_path):
    calls = []

    def respond(request):
        calls.append(str(request.url))
        return httpx.Response(200, content=b"synthetic bytes", headers={"etag": '"example"'})

    fetcher = downloader(tmp_path, respond)
    path = fetcher.fetch("metadata/test.json", "metadata")
    record = json.loads((tmp_path / "manifest.jsonl").read_text())
    assert record["sha256"] == hashlib.sha256(b"synthetic bytes").hexdigest()
    assert record["bytes"] == 15
    assert record["etag"] == '"example"'
    assert record["accessed_at"] and record["url"] == calls[0]
    fetcher.client.close()
    cached = downloader(
        tmp_path, lambda _: pytest.fail("Offline reuse contacted the network"), offline=True
    )
    assert cached.fetch("metadata/test.json", "metadata") == path
    assert len(calls) == 1
    cached.client.close()


def test_tampered_cache_is_rejected(tmp_path):
    fetcher = downloader(tmp_path, lambda _: httpx.Response(200, content=b"original"))
    path = fetcher.fetch("example.pdf", "judgment_pdf")
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed bytes"):
        fetcher.fetch("example.pdf", "judgment_pdf")
    fetcher.client.close()


@pytest.mark.parametrize("key", ["../outside", "/absolute", "a/../../outside", "a\\outside"])
def test_unsafe_source_keys_are_rejected(tmp_path, key):
    fetcher = downloader(tmp_path, lambda _: pytest.fail("Unsafe key reached network"))
    with pytest.raises(ValueError, match="Unsafe S3 key"):
        fetcher.fetch(key, "metadata")
    fetcher.client.close()


def test_oversized_download_leaves_no_object_or_manifest(tmp_path):
    fetcher = downloader(tmp_path, lambda _: httpx.Response(200, content=b"too large"), max_bytes=3)
    with pytest.raises(ValueError, match="safety limit"):
        fetcher.fetch("example.pdf", "judgment_pdf")
    assert not (tmp_path / "raw/example.pdf").exists()
    assert not list(tmp_path.rglob("*.part"))
    assert not (tmp_path / "manifest.jsonl").exists()
    fetcher.client.close()


def test_not_found_is_not_retried_or_recorded_as_success(tmp_path):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(404)

    fetcher = downloader(tmp_path, respond)
    with pytest.raises(httpx.HTTPStatusError):
        fetcher.fetch("missing.pdf", "judgment_pdf")
    assert len(calls) == 1
    assert not (tmp_path / "manifest.jsonl").exists()
    fetcher.client.close()


def test_missing_offline_object_is_actionable(tmp_path):
    fetcher = downloader(
        tmp_path, lambda _: pytest.fail("Offline mode contacted network"), offline=True
    )
    with pytest.raises(FileNotFoundError, match="Offline cache"):
        fetcher.fetch("missing.pdf", "judgment_pdf")
    fetcher.client.close()


def test_frozen_snapshot_rejects_changed_upstream_bytes(tmp_path):
    fetcher = downloader(tmp_path, lambda _: httpx.Response(200, content=b"new upstream"))
    with pytest.raises(ValueError, match="frozen source checksum"):
        fetcher.fetch("example.pdf", "judgment_pdf", expected_sha256="0" * 64)
    assert not (tmp_path / "raw/example.pdf").exists()
    assert not (tmp_path / "manifest.jsonl").exists()
    fetcher.client.close()
