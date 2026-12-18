"""通用小工具：时间、哈希、文件名、时长与 HTML 清理。"""

from __future__ import annotations

import hashlib
import os
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

_UNSAFE = re.compile(r"[^A-Za-z0-9._\-\u4e00-\u9fff]+")
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def from_timestamp(value: float | int | None) -> str | None:
    """Unix 秒/毫秒时间戳转 ISO 字符串。"""
    if value in (None, ""):
        return None
    try:
        ts = float(value)
    except (TypeError, ValueError):
        return None
    if ts > 1e11:  # 毫秒
        ts /= 1000.0
    try:
        return datetime.fromtimestamp(ts, tz=timezone.utc).replace(microsecond=0).isoformat()
    except (OSError, OverflowError, ValueError):
        return None


def normalize_datetime(value: str | None) -> str | None:
    """把常见时间字符串规整为 ISO 8601；无法解析时原样返回。"""
    if not value:
        return None
    text = value.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"):
        try:
            dt = datetime.strptime(text, fmt)
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.replace(microsecond=0).isoformat()
    return text


def parse_duration(value: object) -> float | None:
    """解析时长：秒数、"83"、"1:23"、"01:02:03"、"PT1M23S"。"""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    iso = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?", text)
    if iso:
        h, m, s = (float(g) if g else 0.0 for g in iso.groups())
        return h * 3600 + m * 60 + s
    if re.fullmatch(r"[\d.]+", text):
        try:
            return float(text)
        except ValueError:
            return None
    parts = text.split(":")
    if len(parts) in (2, 3):
        try:
            nums = [float(p) for p in parts]
        except ValueError:
            return None
        if len(nums) == 2:
            return nums[0] * 60 + nums[1]
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    return None


def strip_html(text: str | None) -> str:
    if not text:
        return ""
    return _WS_RE.sub(" ", _TAG_RE.sub("", text)).strip()


def sha256_file(path: str | Path, chunk_size: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_filename(value: str, *, max_len: int = 80) -> str:
    """生成可跨平台使用的文件名（保留中英文与扩展名）。"""
    text = unicodedata.normalize("NFKC", value or "").strip()
    text = _UNSAFE.sub("_", text).strip("._-")
    if not text:
        text = "material"
    if len(text) > max_len:
        stem, dot, ext = text.rpartition(".")
        if dot and 0 < len(ext) <= 8:
            text = stem[: max_len - len(ext) - 1] + "." + ext
        else:
            text = text[:max_len]
    return text


def guess_extension(url: str | None, content_type: str | None = None, fmt: str | None = None) -> str:
    """按显式格式 / Content-Type / URL 后缀推断扩展名。"""
    if fmt:
        clean = fmt.lower().split("/")[-1].split(";")[0].strip()
        if clean and re.fullmatch(r"[a-z0-9]{1,6}", clean):
            return "." + clean
    if content_type:
        mapping = {
            "video/mp4": ".mp4",
            "video/webm": ".webm",
            "video/quicktime": ".mov",
            "video/x-matroska": ".mkv",
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
            "image/gif": ".gif",
            "audio/mpeg": ".mp3",
            "audio/mp4": ".m4a",
            "audio/ogg": ".ogg",
            "audio/wav": ".wav",
            "audio/x-wav": ".wav",
            "audio/flac": ".flac",
        }
        base = content_type.split(";")[0].strip().lower()
        if base in mapping:
            return mapping[base]
    if url:
        path = url.split("?")[0].split("#")[0]
        suffix = os.path.splitext(path)[1].lower()
        if re.fullmatch(r"\.[a-z0-9]{2,5}", suffix):
            return suffix
    return ".bin"


def epoch_sort_key(value: str | None) -> float:
    if not value:
        return 0.0
    try:
        return datetime.fromisoformat(value).timestamp()
    except ValueError:
        return 0.0


def truncate(text: str | None, limit: int = 200) -> str:
    if not text:
        return ""
    return text if len(text) <= limit else text[: limit - 1] + "…"
