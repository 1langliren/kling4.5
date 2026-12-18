"""yt-dlp 封装（YouTube / B 站下载走这里）。"""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

from ..errors import AdapterError, AdapterUnavailable

MAX_HEIGHT = 2160


def load_ytdlp() -> Any:
    try:
        return importlib.import_module("yt_dlp")
    except ImportError as exc:  # pragma: no cover - 依赖缺失场景
        raise AdapterUnavailable(
            "未安装 yt-dlp：pip install 'materialhub[youtube]'（或 pip install yt-dlp）"
        ) from exc


def height_for(quality: str | int | None) -> int:
    text = str(quality or "best").lower().replace("p", "")
    if text in ("", "best", "max", "highest", "none"):
        return MAX_HEIGHT
    if text == "smallest":
        return 360
    try:
        value = int(text)
    except ValueError:
        return MAX_HEIGHT
    if value > 4000:  # 4k/8k 之类
        value = MAX_HEIGHT
    return max(144, min(value, MAX_HEIGHT))


def search_entries(
    expression: str,
    limit: int,
    *,
    cookies_file: str | None = None,
    proxy: str | None = None,
    extra_opts: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    yt_dlp = load_ytdlp()
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": "in_playlist",
        "playlistend": max(1, int(limit)),
        "socket_timeout": 20,
        "retries": 2,
    }
    if cookies_file:
        opts["cookiefile"] = cookies_file
    if proxy:
        opts["proxy"] = proxy
    if extra_opts:
        opts.update(extra_opts)
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(expression, download=False)
    except Exception as exc:
        raise AdapterError(f"yt-dlp 检索失败：{exc}", stage="search") from exc
    entries = (info or {}).get("entries") or []
    return [entry for entry in entries if isinstance(entry, dict)]


def download(
    url: str,
    dest_dir: str | Path,
    *,
    quality: str = "best",
    prefer_format: str | None = None,
    cookies_file: str | None = None,
    proxy: str | None = None,
    referer: str | None = None,
    basename: str | None = None,
) -> tuple[str, dict[str, Any]]:
    """下载单个媒体，返回 (本地路径, info)。"""
    yt_dlp = load_ytdlp()
    Path(dest_dir).mkdir(parents=True, exist_ok=True)
    height = height_for(quality)
    fmt = (
        f"bv*[height<={height}]+ba/b[height<={height}]/b"
        if not prefer_format
        else f"bv*[height<={height}][ext={prefer_format}]+ba/b[ext={prefer_format}]/bv*[height<={height}]+ba/b"
    )
    outtmpl = str(Path(dest_dir) / (basename or "%(title).80B [%(id)s]") ) + ".%(ext)s"
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "format": fmt,
        "outtmpl": outtmpl,
        "retries": 3,
        "fragment_retries": 3,
        "socket_timeout": 30,
        "merge_output_format": "mp4",
        "restrictfilenames": False,
        "windowsfilenames": True,
    }
    if cookies_file:
        opts["cookiefile"] = cookies_file
    if proxy:
        opts["proxy"] = proxy
    if referer:
        opts["http_headers"] = {"Referer": referer}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            path = _downloaded_path(info, ydl)
    except Exception as exc:
        raise AdapterError(f"yt-dlp 下载失败：{exc}", stage="download") from exc
    if not path or not Path(path).exists():
        raise AdapterError("yt-dlp 未产出文件", stage="download")
    return str(path), info or {}


def _downloaded_path(info: dict[str, Any] | None, ydl: Any) -> str | None:
    info = info or {}
    downloads = info.get("requested_downloads") or []
    for item in downloads:
        if item.get("filepath"):
            return str(item["filepath"])
    try:
        candidate = ydl.prepare_filename(info)
    except Exception:  # pragma: no cover
        candidate = None
    if candidate and Path(candidate).exists():
        return candidate
    if candidate:
        stem = Path(candidate).with_suffix("")
        for suffix in (".mp4", ".mkv", ".webm", ".m4a", ".mp3"):
            if Path(str(stem) + suffix).exists():
                return str(stem) + suffix
    return candidate
