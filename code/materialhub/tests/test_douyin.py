"""抖音适配器：通过本地假 DouK FastAPI 服务验证 HTTP 契约、重试与下载。"""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

from materialhub.adapters import create_adapters
from materialhub.adapters.base import AdapterContext
from materialhub.config import Settings
from materialhub.errors import AdapterError
from materialhub.models import SearchQuery, Variant
from materialhub.pipeline import MaterialPipeline
from materialhub.runtime import Runtime


@pytest.fixture
def douk(tmp_path: Path):
    pytest.importorskip("fastapi")
    pytest.importorskip("uvicorn")
    import uvicorn

    from fake_douk import create_app

    media = tmp_path / "media"
    media.mkdir()
    (media / "a.mp4").write_bytes(b"DOUYIN-VIDEO-A" * 64)
    (media / "b.mp4").write_bytes(b"DOUYIN-VIDEO-B" * 64)
    (media / "image.jpg").write_bytes(b"DOUYIN-IMAGE-0" * 32)
    (media / "image2.jpg").write_bytes(b"DOUYIN-IMAGE-1" * 32)
    (media / "cover.jpg").write_bytes(b"COVER" * 10)

    app = create_app(media, cookie="test-cookie")
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    server.install_signal_handlers = lambda: None  # type: ignore[method-assign]
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            if requests.get(f"{base}/health", timeout=1).status_code == 200:
                break
        except requests.RequestException:
            time.sleep(0.05)
    else:  # pragma: no cover
        raise RuntimeError("假 DouK 服务启动失败")

    yield SimpleNamespace(url=base, app=app, state=app.state.data, media=media)
    server.should_exit = True
    thread.join(timeout=5)


def _configure(settings: Settings, douk, cookie: str = "test-cookie") -> Settings:
    settings.douk_base_url = douk.url
    settings.douk_cookie = cookie
    settings.retries = 2
    settings.timeout = 10
    return settings


def _make_adapter(settings: Settings):
    ctx = AdapterContext(settings)
    adapter = create_adapters(["douyin"], ctx)["douyin"]
    return adapter, ctx


def test_douyin_search_parses_video_and_images(settings, douk):
    _configure(settings, douk)
    adapter, _ctx = _make_adapter(settings)
    assert adapter.availability().available is True

    materials = adapter.search(SearchQuery(text="城市夜景", limit=2))
    assert len(materials) == 3
    video = materials[0]
    assert video.uid == "douyin:7300000000000000001"
    assert video.media_type == "video"
    assert video.duration == 12.0
    assert video.resolution == "1920x1080"
    assert video.author == "测试作者"
    assert "城市" in video.tags and "夜景" in video.tags
    assert video.variants and video.variants[0].url.endswith("/media/a.mp4")
    assert video.license.commercial_use is False
    assert video.page_url == "https://www.douyin.com/video/7300000000000000001"
    assert video.extra["statistics"]["digg_count"] == 100

    images = materials[1:]
    assert [m.media_type for m in images] == ["image", "image"]
    assert images[0].uid == "douyin:7300000000000000002_0"
    assert images[0].download_url.endswith("/media/image.jpg")
    assert images[0].page_url.startswith("https://www.douyin.com/note/7300000000000000002")
    assert douk.state["search_calls"] == 1


def test_douyin_wraps_other_endpoints(settings, douk):
    _configure(settings, douk)
    adapter, _ctx = _make_adapter(settings)
    detail = adapter.detail("7300000000000000001")
    assert detail["code"] == 0
    assert detail["data"]["aweme_id"] == "7300000000000000001"
    assert adapter.comments("7300000000000000001")["code"] == 0
    assert adapter.account("sec-1")["data"]["sec_user_id"] == "sec-1"
    assert adapter.share("https://v.douyin.com/xxx")["code"] == 0
    assert douk.state["detail_calls"] == 1
    assert douk.state["comment_calls"] == 1
    assert douk.state["account_calls"] == 1
    assert douk.state["share_calls"] == 1


def test_douyin_retries_on_5xx(settings, douk):
    _configure(settings, douk)
    settings.retries = 3
    adapter, _ctx = _make_adapter(settings)
    adapter.http.retry.base_delay = 0.01
    douk.state["fail_times"] = 2
    materials = adapter.search(SearchQuery(text="城市夜景", limit=1))
    assert materials
    assert douk.state["search_calls"] == 3


def test_douyin_cookie_error_is_reported(settings, douk):
    _configure(settings, douk, cookie="bad-cookie")
    adapter, _ctx = _make_adapter(settings)
    with pytest.raises(AdapterError) as excinfo:
        adapter.search(SearchQuery(text="城市夜景"))
    assert "401" in str(excinfo.value)


def test_douyin_fetch_refreshes_expired_url(settings, douk, tmp_path: Path):
    _configure(settings, douk)
    adapter, _ctx = _make_adapter(settings)
    video = adapter.search(SearchQuery(text="城市夜景", limit=1))[0]
    video.variants = [Variant(url=f"{douk.url}/media/missing.mp4", format="mp4")]
    video.download_url = video.variants[0].url

    result = adapter.fetch(video, tmp_path / "downloads")
    assert Path(result.path).exists()
    assert Path(result.path).read_bytes().startswith(b"DOUYIN-VIDEO-B")
    assert douk.state["detail_calls"] >= 1
    assert len(result.sha256) == 64


def test_douyin_pipeline_download_end_to_end(settings, douk):
    _configure(settings, douk)
    runtime = Runtime.create(settings)
    try:
        report = MaterialPipeline(runtime).run(
            "城市夜景", sources=["douyin"], media_types=["video"], limit=2, max_downloads=2
        )
        assert report.found == 6  # 假服务对两条中文检索词返回相同结果
        assert report.new == 3
        assert report.downloaded == 2
        assert len(report.downloads) == 2
        for entry in report.downloads:
            assert Path(entry["path"]).exists()
            assert entry["sha256"]
        record = runtime.store.get("douyin:7300000000000000001")
        assert record is not None and record.status == "downloaded"
        assert Path(record.local_path or "").exists()
        sidecar = Path(record.local_path or "").with_suffix(".json")
        assert sidecar.exists()
        assert "license_summary" in sidecar.read_text(encoding="utf-8")
    finally:
        runtime.close()


def test_douyin_failure_recorded_in_store(settings, douk):
    _configure(settings, douk)
    settings.retries = 2
    runtime = Runtime.create(settings)
    try:
        douk.state["fail_times"] = 10
        adapter = runtime.get_adapter("douyin")
        adapter.http.retry.base_delay = 0.01
        report, _materials = MaterialPipeline(runtime).search(
            "城市夜景", sources=["douyin"], media_types=["video"], limit=1
        )
        assert report.failed >= 1
        failures = runtime.store.list_failures(source="douyin")
        assert failures
        assert failures[0]["stage"] == "search"
        assert failures[0]["attempts"] == 2
    finally:
        runtime.close()
