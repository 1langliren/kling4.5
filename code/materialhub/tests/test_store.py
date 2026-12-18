from __future__ import annotations

from pathlib import Path

from materialhub.config import Settings
from materialhub.models import STATUS_DOWNLOADED, STATUS_FAILED, Material
from materialhub.store import Store


def _material(sid: str = "1", **kwargs) -> Material:
    return Material(
        source=kwargs.pop("source", "pexels"),
        source_id=sid,
        media_type=kwargs.pop("media_type", "video"),
        title=kwargs.pop("title", f"title-{sid}"),
        page_url=kwargs.pop("page_url", f"https://www.pexels.com/video/{sid}/"),
        **kwargs,
    )


def test_store_list_filters_and_pagination(tmp_path):
    store = Store(tmp_path / "db.sqlite3")
    for index in range(5):
        store.upsert_material(_material(str(index), title=f"城市夜景 {index}"))
    store.upsert_material(_material("img", source="pixabay", media_type="image", title="图片"))
    assert len(store.list_materials(limit=10)) == 6
    assert len(store.list_materials(source="pixabay")) == 1
    assert len(store.list_materials(media_type="image")) == 1
    assert len(store.list_materials(query="城市夜景")) == 5
    page = store.list_materials(limit=2, offset=2)
    assert len(page) == 2
    assert store.list_materials(limit=10, offset=10) == []
    store.close()


def test_store_download_state_and_hash_lookup(tmp_path):
    store = Store(tmp_path / "db.sqlite3")
    store.upsert_material(_material("1"))
    store.update_download(
        "pexels:1", local_path=str(tmp_path / "1.mp4"), sha256="abc123", size_bytes=1024
    )
    record = store.get("pexels:1")
    assert record is not None
    assert record.status == STATUS_DOWNLOADED
    assert record.sha256 == "abc123"
    assert store.find_by_sha256("abc123") is not None
    # 未下载的记录不参与 hash 去重
    store.upsert_material(_material("2"))
    store.update_download("pexels:2", local_path=None, sha256="zzz", size_bytes=None, status=STATUS_FAILED, error="x")
    assert store.find_by_sha256("zzz") is None
    store.close()


def test_store_stats(tmp_path):
    store = Store(tmp_path / "db.sqlite3")
    store.upsert_material(_material("1"))
    store.upsert_material(_material("2", media_type="image"))
    store.update_download("pexels:1", local_path="/tmp/a.mp4", sha256="h1", size_bytes=2048)
    store.record_failure(source="bilibili", stage="search", error="boom", attempts=3)
    stats = store.stats()
    assert stats["materials"] == 2
    assert stats["by_source"] == {"pexels": 2}
    assert stats["by_media_type"] == {"video": 1, "image": 1}
    assert stats["downloaded"] == 1
    assert stats["downloaded_bytes"] == 2048
    assert stats["failures"] == 1
    store.close()


def test_store_failure_records(tmp_path):
    store = Store(tmp_path / "db.sqlite3")
    store.record_failure(source="douyin", stage="search", target="keyword", error="401", attempts=2)
    store.record_failure(source="pexels", stage="download", target="pexels:1", error="404")
    failures = store.list_failures()
    assert len(failures) == 2
    assert failures[0]["source"] == "pexels"  # 倒序
    assert failures[1]["attempts"] == 2
    assert len(store.list_failures(source="douyin")) == 1
    assert store.list_failures(limit=1)[0]["error"] == "404"
    store.close()


def test_store_search_event(tmp_path):
    store = Store(tmp_path / "db.sqlite3")
    store.record_search(source="bilibili", query="城市夜景", request="需求", result_count=8)
    rows = store._conn.execute("SELECT * FROM searches").fetchall()  # noqa: SLF001
    assert len(rows) == 1
    assert rows[0]["result_count"] == 8
    store.close()


def test_settings_env_and_masking(tmp_path: Path):
    env = {
        "MATERIALHUB_HOME": str(tmp_path / "home"),
        "PEXELS_API_KEY": "abc123456789",
        "DOUK_BASE_URL": "http://127.0.0.1:8000",
        "DOUK_COOKIE": "ttwid=secret-cookie-value",
        "MATERIALHUB_RPS_BILIBILI": "0.25",
        "MATERIALHUB_RETRIES": "5",
    }
    settings = Settings.from_env(env=env)
    assert settings.db_path == (tmp_path / "home" / "index.sqlite3")
    assert settings.pexels_api_key == "abc123456789"
    assert settings.rate_limits["bilibili"] == 0.25
    assert settings.retries == 5
    assert settings.douk_cookie == "ttwid=secret-cookie-value"
    summary = settings.summary()
    assert "secret-cookie" not in str(summary)
    assert summary["credentials"]["douyin_cookie"].startswith("ttw")


def test_settings_toml_config(tmp_path: Path):
    config = tmp_path / "config.toml"
    config.write_text(
        """
[paths]
library = "LIB"

[sources.pexels]
api_key = "toml-key"

[rate_limits]
pexels = 2.5
""".replace("LIB", str(tmp_path / "lib")),
        encoding="utf-8",
    )
    settings = Settings.from_env(env={"MATERIALHUB_HOME": str(tmp_path / "home")}, config_file=config)
    assert settings.pexels_api_key == "toml-key"
    assert settings.library_dir == tmp_path / "lib"
    assert settings.rate_limits["pexels"] == 2.5
    assert settings.config_source == str(config)


def test_settings_env_overrides_toml(tmp_path: Path):
    config = tmp_path / "config.toml"
    config.write_text('[sources.pexels]\napi_key = "toml-key"\n', encoding="utf-8")
    settings = Settings.from_env(
        env={"MATERIALHUB_HOME": str(tmp_path / "home"), "PEXELS_API_KEY": "env-key"},
        config_file=config,
    )
    assert settings.pexels_api_key == "env-key"
