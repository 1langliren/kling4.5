"""把上游返回的抖音数据归一化成稳定的输出字段。"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

DEFAULT_TZ = ZoneInfo("Asia/Shanghai")

_MISSING = (None, "", [], {})


def _walk(data: Any, path: str):
    current = data
    for part in path.split("."):
        if isinstance(current, list):
            if not part.isdigit():
                return None
            index = int(part)
            if index >= len(current):
                return None
            current = current[index]
        elif isinstance(current, dict):
            current = current.get(part)
            if current is None:
                return None
        else:
            return None
    return current


def _first(data: dict, paths: tuple[str, ...]):
    for path in paths:
        value = _walk(data, path)
        if value not in _MISSING:
            return value
    return None


def _to_int(value) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        text = value.strip().replace(",", "")
        if text.isdigit():
            return int(text)
    return None


def _format_time(value) -> str:
    """上游通常已格式化为字符串；数字时间戳则按东八区格式化。"""
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    timestamp = _to_int(value)
    if timestamp is None:
        return str(value)
    if timestamp > 10_000_000_000:  # 毫秒
        timestamp //= 1000
    return datetime.fromtimestamp(timestamp, tz=DEFAULT_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _media_url(data: dict) -> str:
    downloads = data.get("downloads")
    if isinstance(downloads, list):
        for item in downloads:
            if isinstance(item, str) and item.startswith("http"):
                return item
    url = _first(
        data,
        (
            "video.play_addr.url_list.0",
            "video.play_addr.url_list",
            "video.download_addr.url_list.0",
            "aweme_detail.video.play_addr.url_list.0",
        ),
    )
    if isinstance(url, list):
        url = url[0] if url else None
    return url if isinstance(url, str) and url.startswith("http") else ""


def normalize_work(
    item: dict,
    *,
    source: str,
    collected_at: str | None = None,
) -> dict:
    """输出字段说明见 README；拿不到的字段留 None（CSV 中为空）。"""
    collected_at = collected_at or datetime.now(tz=DEFAULT_TZ).strftime("%Y-%m-%d %H:%M:%S")
    work_id = _first(item, ("id", "aweme_id", "item_id", "aweme_detail.aweme_id"))
    work_id = str(work_id) if work_id is not None else ""
    share_url = _first(item, ("share_url", "url", "share_info.share_url", "aweme_detail.share_url"))
    if not share_url and work_id:
        share_url = f"https://www.douyin.com/video/{work_id}"
    desc = _first(item, ("desc", "title", "caption", "aweme_detail.desc"))
    nickname = _first(item, ("nickname", "author.nickname", "author_info.nickname", "aweme_detail.author.nickname"))
    sec_uid = _first(item, ("sec_uid", "author.sec_uid", "author_info.sec_uid", "aweme_detail.author.sec_uid"))
    create_time = _first(item, ("create_time", "create_timestamp", "aweme_detail.create_time"))
    digg = _first(item, ("digg_count", "statistics.digg_count", "aweme_detail.statistics.digg_count"))
    comment_count = _first(
        item, ("comment_count", "statistics.comment_count", "aweme_detail.statistics.comment_count")
    )
    collect_count = _first(
        item, ("collect_count", "statistics.collect_count", "aweme_detail.statistics.collect_count")
    )
    share_count = _first(item, ("share_count", "statistics.share_count", "aweme_detail.statistics.share_count"))
    play_count = _first(item, ("play_count", "statistics.play_count", "aweme_detail.statistics.play_count"))
    media_type = _first(item, ("type", "aweme_detail.aweme_type", "media_type"))

    return {
        "work_id": work_id,
        "share_url": share_url or "",
        "desc": (desc or "").strip(),
        "author_nickname": nickname or "",
        "author_sec_uid": sec_uid or "",
        "create_time": _format_time(create_time),
        "digg_count": _to_int(digg),
        "comment_count": _to_int(comment_count),
        "collect_count": _to_int(collect_count),
        "share_count": _to_int(share_count),
        "play_count": _to_int(play_count),
        "media_type": str(media_type) if media_type is not None else "",
        "media_url": _media_url(item),
        "video_path": "",
        "download_status": "skipped",
        "source": source,
        "collected_at": collected_at,
    }


def normalize_comment(
    item: dict,
    *,
    work_id: str,
    source: str,
    collected_at: str | None = None,
) -> dict:
    collected_at = collected_at or datetime.now(tz=DEFAULT_TZ).strftime("%Y-%m-%d %H:%M:%S")
    comment_id = _first(item, ("cid", "comment_id", "id"))
    text = _first(item, ("text", "content", "reply_comment.text"))
    nickname = _first(item, ("nickname", "user.nickname", "user_info.nickname"))
    uid = _first(item, ("uid", "user.uid", "user_info.uid"))
    return {
        "work_id": work_id,
        "comment_id": str(comment_id) if comment_id is not None else "",
        "text": (text or "").strip() if isinstance(text, str) else "",
        "author_nickname": nickname or "",
        "author_uid": str(uid) if uid is not None else "",
        "create_time": _format_time(_first(item, ("create_time", "create_timestamp"))),
        "digg_count": _to_int(_first(item, ("digg_count", "like_count"))),
        "reply_count": _to_int(_first(item, ("reply_comment_total", "reply_count"))),
        "ip_label": _first(item, ("ip_label", "ip_location")) or "",
        "source": source,
        "collected_at": collected_at,
    }
