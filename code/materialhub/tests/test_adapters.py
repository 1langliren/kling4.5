"""适配器契约与解析逻辑测试（不联网，全部使用假 HTTP / mock）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from materialhub.adapters import adapter_classes, create_adapters
from materialhub.adapters.base import BaseAdapter
from materialhub.adapters.bilibili import mixin_key, sign_wbi
from materialhub.errors import AdapterError
from materialhub.models import Availability, SearchQuery

from conftest import fixture_json, install_fake_http


def _adapter(name: str, ctx):
    return create_adapters([name], ctx)[name]


# ---------- 契约 ----------


def test_every_registered_adapter_conforms(adapter_context):
    classes = adapter_classes()
    assert {"douyin", "bilibili", "youtube", "pexels", "pixabay", "internet_archive", "wikimedia"} <= set(classes)
    for name, cls in classes.items():
        assert issubclass(cls, BaseAdapter)
        adapter = cls(adapter_context)
        assert adapter.name == name
        assert adapter.media_types
        assert isinstance(adapter.availability(), Availability)
        assert callable(adapter.search)
        assert callable(adapter.fetch)
        assert callable(adapter.license_info)
        describe = adapter.describe()
        assert describe["display_name"] and describe["media_types"]
        assert adapter.fetch.__func__ is not None


def test_key_based_adapters_report_missing_credentials(adapter_context):
    for name, env_name in (("pexels", "PEXELS_API_KEY"), ("pixabay", "PIXABAY_API_KEY")):
        status = _adapter(name, adapter_context).availability()
        assert status.available is False
        assert env_name in status.reason
        assert status.hint


def test_douyin_requires_base_url_and_cookie(adapter_context):
    adapter = _adapter("douyin", adapter_context)
    assert adapter.availability().available is False
    adapter_context.settings.douk_base_url = "http://127.0.0.1:9"
    assert adapter.availability().available is False
    adapter_context.settings.douk_cookie = "cookie"
    assert adapter.availability().available is True


def test_unavailable_adapter_raises(adapter_context):
    from materialhub.errors import AdapterUnavailable

    adapter = _adapter("pexels", adapter_context)
    with pytest.raises(AdapterUnavailable):
        adapter.search(SearchQuery(text="city"))


# ---------- Pexels ----------


def test_pexels_video_parsing(adapter_context):
    adapter_context.settings.pexels_api_key = "test-key"
    adapter = _adapter("pexels", adapter_context)
    fake = install_fake_http(adapter, {"api.pexels.com/videos/search": fixture_json("pexels_videos.json")})
    materials = adapter.search(SearchQuery(text="city night", media_type="video", limit=2))
    assert len(materials) == 2
    first = materials[0]
    assert first.uid == "pexels:857251"
    assert first.media_type == "video"
    assert first.duration == 14
    assert first.author == "Alice Chen"
    assert first.width == 1920 and first.height == 1080
    assert len(first.variants) == 2
    assert first.license.commercial_use is True
    assert first.license.name == "Pexels License"
    assert fake.calls[0][2]["query"] == "city night"
    assert fake.calls[0][2]["per_page"] == 2


def test_pexels_image_parsing(adapter_context):
    adapter_context.settings.pexels_api_key = "test-key"
    adapter = _adapter("pexels", adapter_context)
    install_fake_http(
        adapter,
        {
            "api.pexels.com/v1/search": {
                "photos": [
                    {
                        "id": 9,
                        "width": 4000,
                        "height": 3000,
                        "url": "https://www.pexels.com/photo/9/",
                        "photographer": "Carol",
                        "alt": "City at night",
                        "src": {"original": "https://img/original.jpg", "large2x": "https://img/large2x.jpg"},
                    }
                ]
            }
        },
    )
    materials = adapter.search(SearchQuery(text="city", media_type="image"))
    assert len(materials) == 1
    assert materials[0].media_type == "image"
    assert materials[0].download_url == "https://img/original.jpg"
    assert materials[0].license.commercial_use is True


# ---------- Pixabay ----------


def test_pixabay_video_parsing(adapter_context):
    adapter_context.settings.pixabay_api_key = "test-key"
    adapter = _adapter("pixabay", adapter_context)
    fake = install_fake_http(adapter, {"pixabay.com/api/videos/": fixture_json("pixabay_videos.json")})
    materials = adapter.search(SearchQuery(text="city", media_type="video", limit=2))
    assert len(materials) == 2
    first = materials[0]
    assert first.duration == 21
    assert first.tags[:2] == ["city", "night"]
    assert first.width == 1920 and first.height == 1080
    assert len(first.variants) == 4
    assert first.license.name == "Pixabay Content License"
    assert fake.calls[0][2]["key"] == "test-key"


# ---------- Wikimedia ----------


def test_wikimedia_video_parsing(adapter_context):
    adapter = _adapter("wikimedia", adapter_context)
    fake = install_fake_http(adapter, {"commons.wikimedia.org": fixture_json("wikimedia.json")})
    materials = adapter.search(SearchQuery(text="city night", media_type="video", limit=3))
    assert len(materials) == 1
    video = materials[0]
    assert video.uid.startswith("wikimedia:")
    assert video.title == "Shanghai skyline at night"
    assert video.media_type == "video"
    assert video.author == "Foo Bar"
    assert video.duration == 12.5
    assert video.resolution == "1920x1080"
    assert video.license.share_alike is True
    assert video.license.attribution_required is True
    assert video.published_at.startswith("2023-05-01")
    assert "gsrsearch" in fake.calls[0][2]


def test_wikimedia_image_uses_scaled_variant(adapter_context):
    adapter = _adapter("wikimedia", adapter_context)
    install_fake_http(adapter, {"commons.wikimedia.org": fixture_json("wikimedia.json")})
    materials = adapter.search(SearchQuery(text="city", media_type="image", limit=3))
    assert len(materials) == 1
    image = materials[0]
    assert image.media_type == "image"
    assert image.variants[0].label == "1600px"
    assert image.license.commercial_use is True  # CC0


# ---------- Internet Archive ----------


def test_internet_archive_parsing(adapter_context):
    adapter = _adapter("internet_archive", adapter_context)
    install_fake_http(
        adapter,
        {
            "advancedsearch": fixture_json("archive_search.json"),
            "archive.org/metadata": fixture_json("archive_metadata.json"),
        },
    )
    materials = adapter.search(SearchQuery(text="night city", media_type="video", limit=1))
    assert len(materials) == 1
    material = materials[0]
    assert material.uid == "internet_archive:night-city-footage"
    assert material.title == "Night City Stock Footage"
    assert material.author == "Archive Contributor, Second Creator"
    assert material.duration == 150
    assert material.width == 1920 and material.height == 1080
    assert all(v.format != "jpg" for v in material.variants)
    assert material.license.commercial_use is True
    assert material.license.attribution_required is True
    assert material.tags[0] == "city"
    assert material.page_url.endswith("/details/night-city-footage")


def test_internet_archive_returns_empty_without_files(adapter_context):
    adapter = _adapter("internet_archive", adapter_context)
    install_fake_http(
        adapter,
        {
            "advancedsearch": fixture_json("archive_search.json"),
            "archive.org/metadata": {"metadata": {"title": "x"}, "files": []},
        },
    )
    assert adapter.search(SearchQuery(text="x", media_type="video", limit=1)) == []


# ---------- Bilibili ----------


def _bili_nav() -> dict:
    return {
        "code": -101,
        "message": "账号未登录",
        "data": {
            "isLogin": False,
            "wbi_img": {
                "img_url": "https://i0.hdslb.com/bfs/wbi/7cd084941338484aae1ad9425b84077c.png",
                "sub_url": "https://i0.hdslb.com/bfs/wbi/4932caff0ff746eab6f01bf08b70ac45.png",
            },
        },
    }


def _bili_item() -> dict:
    return {
        "type": "video",
        "id": 463713196,
        "author": "赛博牛仔",
        "mid": 11469733,
        "typename": "影视剪辑",
        "arcurl": "http://www.bilibili.com/video/av463713196",
        "aid": 463713196,
        "bvid": "BV1cL411V7Nf",
        "title": '超高质量【<em class="keyword">城市夜景</em>】',
        "description": "高质量素材",
        "pic": "//i2.hdslb.com/bfs/archive/a.jpg",
        "play": 215178,
        "video_review": 67,
        "favorites": 4337,
        "tag": "风景,夜景,航拍,旅行,延时摄影,素材,夜晚,4K,城市,摄影",
        "review": 506,
        "pubdate": 1690000000,
        "duration": "3:34",
    }


def test_bilibili_wbi_signing_is_stable():
    key = mixin_key(
        "https://i0.hdslb.com/bfs/wbi/7cd084941338484aae1ad9425b84077c.png",
        "https://i0.hdslb.com/bfs/wbi/4932caff0ff746eab6f01bf08b70ac45.png",
    )
    assert len(key) == 32
    signed = sign_wbi({"keyword": "城市夜景", "page": 1}, key, timestamp=1700000000)
    assert signed["wts"] == 1700000000
    assert signed["w_rid"] == sign_wbi({"keyword": "城市夜景", "page": 1}, key, timestamp=1700000000)["w_rid"]
    assert signed["w_rid"] != sign_wbi({"keyword": "城市夜景", "page": 2}, key, timestamp=1700000000)["w_rid"]


def test_bilibili_search_parsing(adapter_context):
    adapter = _adapter("bilibili", adapter_context)
    fake = install_fake_http(
        adapter,
        {
            "web-interface/nav": _bili_nav(),
            "finger/spi": {"code": 0, "data": {"b_3": "buvid3-value", "b_4": "buvid4-value"}},
            "search/type": {"code": 0, "data": {"result": [_bili_item()]}},
        },
    )
    materials = adapter.search(SearchQuery(text="城市夜景", limit=3, extra={"tags": ["城市"]}))
    assert len(materials) == 1
    material = materials[0]
    assert material.uid == "bilibili:BV1cL411V7Nf"
    assert material.title == "超高质量【城市夜景】"
    assert material.duration == 214
    assert material.author == "赛博牛仔"
    assert material.published_at.startswith("2023-")
    assert material.license.commercial_use is False
    assert "城市" in material.tags and "夜景" in material.tags
    search_call = [call for call in fake.calls if "search/type" in call[1]][0]
    assert "w_rid" in search_call[2] and "wts" in search_call[2]


def test_bilibili_v_voucher_retries_once(adapter_context, monkeypatch):
    monkeypatch.setattr("materialhub.adapters.bilibili.time.sleep", lambda _: None)
    adapter = _adapter("bilibili", adapter_context)
    install_fake_http(
        adapter,
        {
            "web-interface/nav": _bili_nav(),
            "finger/spi": {"code": 0, "data": {"b_3": "b3", "b_4": "b4"}},
            "search/type": [
                {"code": 0, "data": {"v_voucher": "voucher-token"}},
                {"code": 0, "data": {"result": [_bili_item()]}},
            ],
        },
    )
    materials = adapter.search(SearchQuery(text="城市夜景"))
    assert len(materials) == 1


def test_bilibili_reports_error_code(adapter_context):
    adapter = _adapter("bilibili", adapter_context)
    install_fake_http(
        adapter,
        {
            "web-interface/nav": _bili_nav(),
            "finger/spi": {"code": 0, "data": {"b_3": "b3", "b_4": "b4"}},
            "search/type": {"code": -412, "message": "request was banned"},
        },
    )
    with pytest.raises(AdapterError) as excinfo:
        adapter.search(SearchQuery(text="城市夜景"))
    assert "-412" in str(excinfo.value)


# ---------- YouTube ----------


def test_youtube_search_uses_ytdlp(adapter_context, monkeypatch):
    entry = {
        "id": "abc123",
        "title": "City night aerial",
        "duration": 42,
        "uploader": "Creator",
        "channel": "Creator",
        "timestamp": 1690000000,
        "tags": ["city", "night"],
        "thumbnails": [{"url": "https://i.ytimg.com/x.jpg"}],
        "license": "Creative Commons Attribution license (reuse allowed)",
    }
    monkeypatch.setattr(
        "materialhub.adapters._ytdlp.search_entries", lambda expr, limit, **kw: [entry]
    )
    adapter = _adapter("youtube", adapter_context)
    materials = adapter.search(SearchQuery(text="city night", limit=1))
    assert len(materials) == 1
    assert materials[0].uid == "youtube:abc123"
    assert materials[0].duration == 42
    assert materials[0].license.commercial_use is True


def test_youtube_fetch_uses_ytdlp(adapter_context, monkeypatch, tmp_path: Path):
    output = tmp_path / "video.mp4"
    output.write_bytes(b"fake-video-bytes")
    monkeypatch.setattr(
        "materialhub.adapters._ytdlp.download",
        lambda *a, **kw: (str(output), {"id": "abc123"}),
    )
    adapter = _adapter("youtube", adapter_context)
    from materialhub.models import Material

    material = Material(
        source="youtube", source_id="abc123", media_type="video",
        title="t", page_url="https://www.youtube.com/watch?v=abc123",
    )
    result = adapter.fetch(material, tmp_path / "out", quality="720")
    assert Path(result.path).exists()
    assert result.size_bytes == len(b"fake-video-bytes")
    assert len(result.sha256) == 64
