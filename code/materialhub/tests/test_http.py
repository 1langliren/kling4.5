"""HTTP 基础设施测试：限速、重试、下载与错误映射。"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from materialhub.errors import HTTPStatusError
from materialhub.http import HttpClient, RateLimiter, RetryPolicy


def _client(**kwargs) -> HttpClient:
    return HttpClient(
        source="test",
        timeout=5,
        limiter=RateLimiter(1000),
        retry=RetryPolicy(attempts=kwargs.pop("attempts", 3), base_delay=0.01),
        **kwargs,
    )


def test_rate_limiter_spaces_requests():
    limiter = RateLimiter(20)
    start = time.monotonic()
    limiter.acquire()
    limiter.acquire()
    assert time.monotonic() - start >= 0.04


def test_client_retries_503(file_server):
    client = _client()
    response = client.request("GET", f"{file_server.base_url}/flaky")
    assert response.status_code == 200
    assert file_server.counters["/flaky"] >= 3


def test_client_raises_after_retries_exhausted(file_server):
    client = _client(attempts=2)
    with pytest.raises(HTTPStatusError) as excinfo:
        client.request("GET", f"{file_server.base_url}/flaky")
    assert excinfo.value.status == 503
    assert getattr(excinfo.value, "attempts") == 2


def test_client_404_is_not_retried(file_server):
    client = _client()
    with pytest.raises(HTTPStatusError) as excinfo:
        client.request("GET", f"{file_server.base_url}/files/missing.mp4")
    assert excinfo.value.status == 404
    assert getattr(excinfo.value, "attempts") == 1


def test_download_writes_file_and_hash(file_server, tmp_path: Path):
    client = _client()
    result = client.download(file_server.url("a.mp4"), tmp_path / "dl", basename="clip")
    path = Path(result.path)
    assert path.exists()
    assert path.read_bytes() == (file_server.directory / "a.mp4").read_bytes()
    assert result.size_bytes == len(path.read_bytes())
    assert len(result.sha256) == 64
    assert not list((tmp_path / "dl").glob("*.part"))


def test_download_enforces_max_bytes(file_server, tmp_path: Path):
    client = _client()
    with pytest.raises(HTTPStatusError):
        client.download(
            file_server.url("a.mp4"), tmp_path / "dl", basename="clip", max_bytes=10
        )
    assert not list((tmp_path / "dl").glob("*"))
    assert not list((tmp_path / "dl").glob("*.part"))


def test_get_json_reports_invalid_payload(file_server):
    client = _client()
    with pytest.raises(HTTPStatusError):
        client.get_json(file_server.url("a.mp4"))
