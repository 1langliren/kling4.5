"""Pexels（免费视频/图片素材库，需要 API Key）。"""

from __future__ import annotations

from ..license import platform_license
from ..models import Availability, License, Material, SearchQuery, Variant
from ..util import strip_html
from .base import BaseAdapter
from .registry import register

API_ROOT = "https://api.pexels.com"


@register
class PexelsAdapter(BaseAdapter):
    name = "pexels"
    display_name = "Pexels"
    media_types = ("video", "image")
    preferred_languages = ("en", "zh")
    requires_env = ("PEXELS_API_KEY",)
    terms_url = "https://www.pexels.com/license/"
    max_query_chars = 80

    def availability(self) -> Availability:
        if not self.settings.pexels_api_key:
            return Availability(
                available=False,
                reason="未配置 PEXELS_API_KEY",
                hint="export PEXELS_API_KEY=<your key>（https://www.pexels.com/api/）",
            )
        return Availability(available=True, reason="就绪")

    def search(self, query: SearchQuery) -> list[Material]:
        self.require_available()
        media_type = query.media_type or "video"
        if media_type == "video":
            return self._search_videos(query)
        if media_type == "image":
            return self._search_photos(query)
        return []

    # ---------- 视频 ----------

    def _search_videos(self, query: SearchQuery) -> list[Material]:
        payload = self.http.get_json(
            f"{API_ROOT}/videos/search",
            params={
                "query": query.text[: self.max_query_chars],
                "per_page": _per_page(query.limit),
                "page": 1,
            },
            headers=self._headers(),
        )
        result: list[Material] = []
        for item in payload.get("videos") or []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            variants = [
                Variant(
                    url=file.get("link"),
                    format=(file.get("file_type") or "video/mp4").split("/")[-1],
                    width=file.get("width"),
                    height=file.get("height"),
                    label=file.get("quality"),
                )
                for file in item.get("video_files") or []
                if file.get("link")
            ]
            best = max(variants, key=lambda v: (v.height or 0, v.width or 0), default=None)
            user = item.get("user") or {}
            result.append(
                Material(
                    source=self.name,
                    source_id=str(item["id"]),
                    media_type="video",
                    title=strip_html(item.get("url") or f"Pexels video {item['id']}"),
                    page_url=item.get("url") or f"https://www.pexels.com/video/{item['id']}/",
                    download_url=best.url if best else None,
                    author=user.get("name"),
                    duration=item.get("duration"),
                    width=item.get("width"),
                    height=item.get("height"),
                    tags=_tags(query),
                    license=self.license_info(None),
                    variants=variants,
                    extra={"cover": item.get("image"), "provider": "pexels", "author_url": user.get("url")},
                )
            )
        return result

    # ---------- 图片 ----------

    def _search_photos(self, query: SearchQuery) -> list[Material]:
        payload = self.http.get_json(
            f"{API_ROOT}/v1/search",
            params={
                "query": query.text[: self.max_query_chars],
                "per_page": _per_page(query.limit),
                "page": 1,
                "orientation": "landscape",
            },
            headers=self._headers(),
        )
        result: list[Material] = []
        for item in payload.get("photos") or []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            src = item.get("src") or {}
            variants = [
                Variant(
                    url=src.get("original"),
                    format="jpg",
                    width=item.get("width"),
                    height=item.get("height"),
                    label="original",
                ),
                Variant(url=src.get("large2x"), format="jpg", label="large2x"),
                Variant(url=src.get("large"), format="jpg", label="large"),
            ]
            variants = [v for v in variants if v.url]
            result.append(
                Material(
                    source=self.name,
                    source_id=str(item["id"]),
                    media_type="image",
                    title=strip_html(item.get("alt") or f"Pexels photo {item['id']}"),
                    page_url=item.get("url") or f"https://www.pexels.com/photo/{item['id']}/",
                    download_url=variants[0].url if variants else None,
                    author=item.get("photographer"),
                    width=item.get("width"),
                    height=item.get("height"),
                    tags=_tags(query),
                    license=self.license_info(None),
                    variants=variants,
                    extra={
                        "avg_color": item.get("avg_color"),
                        "provider": "pexels",
                        "author_url": item.get("photographer_url"),
                    },
                )
            )
        return result

    def license_info(self, material: Material | None) -> License:
        return platform_license("pexels")

    def _headers(self) -> dict[str, str]:
        return {"Authorization": self.settings.pexels_api_key or "", "Accept": "application/json"}


def _per_page(limit: int) -> int:
    return max(1, min(int(limit or 10), 80))


def _tags(query: SearchQuery) -> list[str]:
    tags = [t for t in query.text.split() if t]
    tags.extend(["pexels", "free stock"])
    return list(dict.fromkeys(tags))[:10]
