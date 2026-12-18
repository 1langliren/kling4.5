from douyin_collector.normalize import normalize_comment, normalize_work


def test_normalize_upstream_style_item():
    item = {
        "id": "7300000000000000001",
        "desc": "AI 短片",
        "share_url": "https://www.douyin.com/video/7300000000000000001",
        "create_time": "2026-12-01 09:12:00",
        "nickname": "AI影像实验室",
        "sec_uid": "MS4wLjABAAAAx",
        "digg_count": 12800,
        "comment_count": 321,
        "downloads": ["https://cdn.example.com/v.mp4"],
        "type": "视频",
    }
    record = normalize_work(item, source="search:test")
    assert record["work_id"] == "7300000000000000001"
    assert record["share_url"].endswith("/7300000000000000001")
    assert record["desc"] == "AI 短片"
    assert record["author_nickname"] == "AI影像实验室"
    assert record["author_sec_uid"] == "MS4wLjABAAAAx"
    assert record["create_time"] == "2026-12-01 09:12:00"
    assert record["digg_count"] == 12800
    assert record["comment_count"] == 321
    assert record["media_url"].startswith("https://cdn.example.com/")
    assert record["download_status"] == "skipped"
    assert record["source"] == "search:test"


def test_normalize_missing_fields_stay_empty():
    record = normalize_work({"id": "7300000000000000002"}, source="account:x")
    assert record["digg_count"] is None
    assert record["comment_count"] is None
    assert record["author_nickname"] == ""
    assert record["create_time"] == ""
    assert record["share_url"] == "https://www.douyin.com/video/7300000000000000002"


def test_normalize_raw_alias_and_timestamp():
    raw = {
        "aweme_detail": {
            "aweme_id": "7300000000000000003",
            "desc": "原始结构",
            "create_time": 1764650000,
            "author": {"nickname": "别名作者", "sec_uid": "SEC"},
            "statistics": {"digg_count": "1,234", "comment_count": 12},
            "video": {"play_addr": {"url_list": ["https://cdn.example.com/raw.mp4"]}},
        }
    }
    record = normalize_work(raw, source="video:x")
    assert record["work_id"] == "7300000000000000003"
    assert record["author_nickname"] == "别名作者"
    assert record["digg_count"] == 1234
    assert record["comment_count"] == 12
    assert record["media_url"] == "https://cdn.example.com/raw.mp4"
    # 时间戳按东八区格式化
    assert record["create_time"].startswith("2025-12-02")


def test_normalize_comment():
    item = {
        "cid": "7400000000000000001",
        "text": "很喜欢",
        "nickname": "观众",
        "uid": "200000000001",
        "create_time": "2026-12-02 10:33:20",
        "digg_count": 8,
        "reply_comment_total": 2,
        "ip_label": "上海",
    }
    record = normalize_comment(item, work_id="7300000000000000001", source="comment:x")
    assert record["comment_id"] == "7400000000000000001"
    assert record["work_id"] == "7300000000000000001"
    assert record["text"] == "很喜欢"
    assert record["reply_count"] == 2
    assert record["ip_label"] == "上海"


def test_comment_missing_counts():
    record = normalize_comment({"cid": "1"}, work_id="2", source="comment:2")
    assert record["digg_count"] is None
    assert record["reply_count"] is None
    assert record["author_nickname"] == ""
