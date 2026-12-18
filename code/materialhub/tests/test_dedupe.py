from __future__ import annotations

from materialhub.dedupe import dedupe_materials, normalize_url
from materialhub.models import STATUS_DUPLICATE, Material
from materialhub.store import Store


def material(source: str, sid: str, url: str, **kwargs) -> Material:
    return Material(
        source=source,
        source_id=sid,
        media_type="video",
        title=kwargs.pop("title", f"title-{sid}"),
        page_url=url,
        **kwargs,
    )


def test_normalize_url_strips_tracking_and_sorts_query():
    raw = "https://www.Example.com/video/123/?utm_source=share&spm_id_from=333.1&b=2&a=1#t=3"
    assert normalize_url(raw) == "https://example.com/video/123?a=1&b=2"


def test_normalize_url_handles_mobile_host_scheme_and_trailing_slash():
    assert normalize_url("m.bilibili.com/video/BV1xx/") == "https://bilibili.com/video/BV1xx"
    assert normalize_url("http://example.com/a//b/") == "http://example.com/a/b"
    assert normalize_url("") == ""


def test_normalize_url_keeps_meaningful_query():
    url = "https://www.youtube.com/watch?v=abc123&list=PL1&si=track"
    assert normalize_url(url) == "https://youtube.com/watch?list=PL1&v=abc123"


def test_dedupe_batch_ignores_tracking_variants():
    first = material("pexels", "1", "https://www.pexels.com/video/1/?utm_source=a")
    second = material("douyin", "2", "https://pexels.com/video/1")
    third = material("pexels", "3", "https://www.pexels.com/video/3/")
    result = dedupe_materials([first, second, third])
    assert [m.source_id for m in result.unique] == ["1", "3"]
    assert result.duplicate_count == 1
    assert second.status == STATUS_DUPLICATE


def test_dedupe_against_existing_store(tmp_path):
    store = Store(tmp_path / "index.sqlite3")
    store.upsert_material(material("pexels", "1", "https://www.pexels.com/video/1/"))
    again = material("pexels", "9", "https://pexels.com/video/1?utm_medium=x")
    result = dedupe_materials([again], store)
    assert result.unique == []
    assert result.duplicates[0][1] == "existing"
    assert "pexels:1" in (again.error or "")
    store.close()


def test_dedupe_same_source_id_different_url():
    first = material("bilibili", "BV1", "https://www.bilibili.com/video/BV1")
    second = material("bilibili", "BV1", "https://www.bilibili.com/video/BV1/?spm_id_from=1")
    result = dedupe_materials([first, second])
    assert len(result.unique) == 1
    assert result.duplicates[0][1] == "batch"
