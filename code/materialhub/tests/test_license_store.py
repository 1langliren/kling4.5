from __future__ import annotations

import json

from materialhub.license import assess, license_from_cc, license_from_url, platform_license
from materialhub.models import License, Material
from materialhub.store import Store


def test_license_cc_by_sa_flags():
    lic = license_from_cc("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/")
    assert lic is not None
    assert lic.commercial_use is True
    assert lic.attribution_required is True
    assert lic.share_alike is True
    assert lic.derivatives is True
    assert lic.url == "https://creativecommons.org/licenses/by-sa/4.0/"
    assert any("署名" in r for r in lic.restrictions)


def test_license_cc_by_nc_nd_blocks_commercial_and_derivatives():
    lic = license_from_cc("CC BY-NC-ND 4.0")
    assert lic is not None
    assert lic.commercial_use is False
    assert lic.derivatives is False
    assert "NC" in lic.name and "ND" in lic.name
    assessment = assess(lic, intended_use="commercial")
    assert assessment.allowed is False
    assert any("禁止商业" in r for r in assessment.reasons)


def test_license_cc0_and_public_domain():
    cc0 = license_from_cc("CC0")
    assert cc0 is not None and cc0.commercial_use is True and cc0.attribution_required is False
    pd = license_from_cc("Public domain")
    assert pd is not None and pd.commercial_use is True


def test_license_from_url():
    by = license_from_url("https://creativecommons.org/licenses/by/4.0/")
    assert by.commercial_use is True and by.attribution_required is True
    zero = license_from_url("https://creativecommons.org/publicdomain/zero/1.0/")
    assert zero.commercial_use is True
    unknown = license_from_url("https://example.com/some-license")
    assert unknown.commercial_use is None


def test_unknown_license_text_is_not_treated_as_free():
    lic = license_from_cc("All rights reserved")
    assert lic is not None
    assert lic.commercial_use is None
    assessment = assess(lic, intended_use="commercial")
    assert assessment.allowed is None


def test_platform_license_presets():
    douyin = platform_license("douyin")
    assert douyin.commercial_use is False
    assert douyin.redistribution_allowed is False
    pexels = platform_license("pexels")
    assert pexels.commercial_use is True
    assert assess(pexels).allowed is True


def test_license_roundtrip_and_summary():
    lic = license_from_cc("CC BY 4.0")
    assert lic is not None
    restored = License.from_dict(lic.to_dict())
    assert restored == lic
    assert "CC BY" in lic.summary()


def test_store_persists_license_json(tmp_path):
    store = Store(tmp_path / "db.sqlite3")
    material = Material(
        source="wikimedia",
        source_id="1",
        media_type="image",
        title="x",
        page_url="https://commons.wikimedia.org/wiki/File:X.jpg",
        license=license_from_cc("CC BY-SA 4.0"),
        tags=["city", "night"],
    )
    record, inserted = store.upsert_material(material)
    assert inserted is True
    loaded = store.get("wikimedia:1")
    assert loaded is not None
    assert loaded.license.share_alike is True
    assert loaded.tags == ["city", "night"]
    store.close()
    # 重新打开仍然存在
    reopened = Store(tmp_path / "db.sqlite3")
    assert reopened.get("wikimedia:1") is not None
    reopened.close()


def test_store_upsert_keeps_download_state(tmp_path):
    store = Store(tmp_path / "db.sqlite3")
    material = Material(
        source="pexels", source_id="1", media_type="video", title="a",
        page_url="https://www.pexels.com/video/1/",
    )
    store.upsert_material(material)
    store.update_download(
        "pexels:1", local_path="/tmp/a.mp4", sha256="deadbeef", size_bytes=10
    )
    refreshed = Material.from_dict(material.to_dict())
    refreshed.title = "b"
    refreshed.page_url = "https://pexels.com/video/1?utm_source=x"
    record, inserted = store.upsert_material(refreshed)
    assert inserted is False
    assert record.title == "b"
    assert record.local_path == "/tmp/a.mp4"
    assert record.sha256 == "deadbeef"
    assert json.loads(json.dumps(record.to_dict()))["uid"] == "pexels:1"
    store.close()
