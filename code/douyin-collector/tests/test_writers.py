import csv
import json

from douyin_collector.writers import DatasetWriter


def _record(work_id: str, comment_count=None):
    return {
        "work_id": work_id,
        "share_url": f"https://www.douyin.com/video/{work_id}",
        "desc": "示例",
        "author_nickname": "作者",
        "author_sec_uid": "sec",
        "create_time": "2026-12-01 00:00:00",
        "digg_count": 1,
        "comment_count": comment_count,
        "collect_count": None,
        "share_count": None,
        "play_count": None,
        "media_type": "视频",
        "media_url": "",
        "video_path": "",
        "download_status": "skipped",
        "source": "test",
        "collected_at": "2026-12-10 00:00:00",
    }


def test_writer_dedup_and_csv_blank(tmp_path):
    writer = DatasetWriter(tmp_path, "works", list(_record("1").keys()), "work_id", resume=True)
    assert writer.add(_record("1")) is True
    assert writer.add(_record("1")) is False
    assert writer.add(_record("2", comment_count=None)) is True
    writer.close()

    lines = (tmp_path / "works.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["work_id"] == "1"

    with (tmp_path / "works.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["work_id"] == "1"
    assert rows[1]["comment_count"] == ""  # 取不到留空
    assert rows[1]["digg_count"] == "1"


def test_writer_resume_and_overwrite(tmp_path):
    first = DatasetWriter(tmp_path, "works", list(_record("1")), "work_id", resume=True)
    first.add(_record("1"))
    first.close()

    resumed = DatasetWriter(tmp_path, "works", list(_record("1")), "work_id", resume=True)
    assert resumed.is_known("1")
    assert resumed.add(_record("1")) is False
    resumed.close()
    assert len((tmp_path / "works.jsonl").read_text(encoding="utf-8").strip().splitlines()) == 1

    fresh = DatasetWriter(tmp_path, "works", list(_record("1")), "work_id", resume=False)
    assert not fresh.is_known("1")
    fresh.add(_record("1"))
    fresh.close()
    assert len((tmp_path / "works.jsonl").read_text(encoding="utf-8").strip().splitlines()) == 1
