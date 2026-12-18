"""YouTube（检索与下载均通过 yt-dlp，不绕过登录/付费墙）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..license import license_from_cc, platform_license
from ..models import Availability, FetchResult, License, Material, SearchQuery, Variant
from ..util import from_timestamp, safe_filename, sha256_file
from . import _ytdlp
from .base import BaseAdapter
from .registry import register


@register
class YouTubeAdapter(BaseAdapter):
    name = "youtube"
    display_name = "YouTube"
    media_types = ("video", "audio")
    preferred_languages = ("en", "zh")
    requires_env = ("yt-dlp",)
    terms_url = "https://www.youtube.com/static?template=terms"
    max_query_chars = 100

    def availability(self) -> Availability:
        try:
            import yt_dlp  # noqa: F401
        except ImportError:
            return Availability(
                available=False,
                reason="未安装 yt-dlp",
                hint="pip install 'materialhub[youtube]'",
            )
        return Availability(available=True, reason="就绪（需要网络可达 YouTube）")

    def search(self, query: SearchQuery) -> list[Material]:
        self.require_available()
        limit = max(1, min(query.limit, 30))
        entries = _ytdlp.search_entries(
            f"ytsearch{limit}:{query.text[: self.max_query_chars]}",
            limit,
            cookies_file=self.settings.youtube_cookies_file,
            proxy=self.settings.proxy,
        )
        materials: list[Material] = []
        for entry in entries:
            material = self._to_material(entry, query.media_type or "video")
            if material is not None:
                materials.append(material)
        return materials

    def _to_material(self, entry: dict[str, Any], media_type: str = "video") -> Material | None:
        video_id = entry.get("id")
        if not video_id:
            return None
        duration = entry.get("duration")
        thumbs = entry.get("thumbnails") or []
        cover = thumbs[-1].get("url") if thumbs else entry.get("thumbnail")
        variants = [Variant(url=f"https://www.youtube.com/watch?v={video_id}", label="yt-dlp")]
        material_license = platform_license("youtube")
        if str(entry.get("license") or "").lower().startswith("creative commons"):
            parsed = license_from_cc("CC BY", "https://creativecommons.org/licenses/by/4.0/")
            if parsed is not None:
                material_license = parsed
                material_license.note = "视频标注为 Creative Commons（CC BY），使用前请在视频页复核。"
        return Material(
            source=self.name,
            source_id=str(video_id),
            media_type=media_type,
            title=str(entry.get("title") or f"YouTube {video_id}"),
            page_url=f"https://www.youtube.com/watch?v={video_id}",
            download_url=None,
            author=entry.get("uploader") or entry.get("channel"),
            published_at=from_timestamp(entry.get("timestamp") or entry.get("release_timestamp")),
            duration=float(duration) if duration else None,
            width=entry.get("width"),
            height=entry.get("height"),
            tags=_tags(entry),
            license=material_license,
            variants=variants,
            description=(entry.get("description") or "")[:500] or None,
            extra={"cover": cover, "view_count": entry.get("view_count"), "provider": "youtube"},
        )

    def fetch(
        self,
        material: Material,
        dest_dir: str | Path,
        *,
        quality: str = "best",
        prefer_format: str | None = None,
    ) -> FetchResult:
        self.require_available()
        url = material.page_url or f"https://www.youtube.com/watch?v={material.source_id}"
        path, _info = _ytdlp.download(
            url,
            dest_dir,
            quality=quality,
            prefer_format=prefer_format,
            cookies_file=self.settings.youtube_cookies_file,
            proxy=self.settings.proxy,
            basename=safe_filename(f"youtube_{material.source_id}"),
        )
        return FetchResult(
            path=path,
            sha256=sha256_file(path),
            size_bytes=Path(path).stat().st_size,
            variant=Variant(url=url, label="yt-dlp"),
        )

    def license_info(self, material: Material | None) -> License:
        return material.license if material is not None else platform_license("youtube")


def _tags(entry: dict[str, Any]) -> list[str]:
    tags = [str(t) for t in (entry.get("tags") or [])][:8]
    tags.append("youtube")
    return list(dict.fromkeys(tags))
