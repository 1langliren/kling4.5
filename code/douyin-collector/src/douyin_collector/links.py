"""链接与 ID 解析。"""

from __future__ import annotations

import re

WORK_ID_PATTERNS = (
    re.compile(r"/video/(\d{6,})"),
    re.compile(r"/note/(\d{6,})"),
    re.compile(r"/share/video/(\d{6,})"),
    re.compile(r"[?&]modal_id=(\d{6,})"),
    re.compile(r"[?&]aweme_id=(\d{6,})"),
    re.compile(r"^\s*(\d{15,25})\s*$"),
)
SEC_UID_PATTERN = re.compile(r"/user/([^/?#\s]+)")
SHORT_URL_PATTERN = re.compile(r"https?://(?:v\.douyin\.com|www\.iesdouyin\.com)/[^\s]+")


def extract_work_id(text: str) -> str:
    for pattern in WORK_ID_PATTERNS:
        match = pattern.search(text or "")
        if match:
            return match.group(1)
    raise ValueError(f"无法从 {text!r} 中解析作品 ID，请直接使用 --id 传入纯数字 ID")


def extract_sec_uid(text: str) -> str:
    match = SEC_UID_PATTERN.search(text or "")
    if not match:
        raise ValueError(f"无法从 {text!r} 中解析 sec_uid，请直接使用 --sec-uid 传入")
    return match.group(1)


def is_short_url(text: str) -> bool:
    return bool(SHORT_URL_PATTERN.search(text or ""))
