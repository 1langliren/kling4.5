"""Pixabay（免费视频/图片素材库，需要 API Key）。"""

from __future__ import annotations

from ..license import platform_license
from ..models import Availability, License, Material, SearchQuery, Variant
from ..util import parse_duration, strip_html
from .base import BaseAdapter
from .registry import register

API_ROOT = "https://pixabay.com/api"


@register
class PixabayAdapter(BaseAdapter):
    name = "pixabay"
    display_name = "Pixabay"
    media_types = ("video", "image")
    preferred_languages = ("en", "zh")
    requires_env = ("PIXABAY_API_KEY",)
    terms_url = "https://pixabay.com/service/license-summary/"
    max_query_chars = 80

    def availability(self) -> Availability:
        if not self.settings.pixabay_api_key:
            return Availability(
                available=False,
                reason="未配置 PIXABAY_API_KEY",
                hint="export PIXABAY_API_KEY=<your key>（https://pixabay.com/api/docs/）",
            )
        return Availability(available=True, reason="就绪")

    def search(self, query: SearchQuery) -> list[Material]:
        self.require_available()
        media_type = query.media_type or "video"
        if media_type == "video":
            return self._search_videos(query)
        if media_type == "image":
            return self._search_images(query)
        return []

    def _search_videos(self, query: SearchQuery) -> list[Material]:
        payload = self.http.get_json(
            f"{API_ROOT}/videos/",
            params={
                "key": self.settings.pixabay_api_key,
                "q": query.text[: self.max_query_chars],
                "per_page": _per_page(query.limit),
                "page": 1,
                "safesearch": "true",
                "video_type": "film",
            },
        )
        result: list[Material] = []
        for item in payload.get("hits") or []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            videos = item.get("videos") or {}
            variants: list[Variant] = []
            for label in ("large", "medium", "small", "tiny"):
                data = videos.get(label) or {}
                if data.get("url"):
                    variants.append(
                        Variant(
                            url=data["url"],
                            format="mp4",
                            width=data.get("width"),
                            height=data.get("height"),
                            size_bytes=data.get("size"),
                            label=label,
                        )
                    )
            best = variants[0] if variants else None
            result.append(
                Material(
                    source=self.name,
                    source_id=str(item["id"]),
                    media_type="video",
                    title=strip_html(item.get("tags") or f"Pixabay video {item['id']}"),
                    page_url=item.get("pageURL") or f"https://pixabay.com/videos/id-{item['id']}/",
                    download_url=best.url if best else None,
                    author=item.get("user"),
                    duration=parse_duration(item.get("duration")),
                    width=best.width if best else None,
                    height=best.height if best else None,
                    tags=_split_tags(item.get("tags")),
                    license=self.license_info(None),
                    variants=variants,
                    extra={"provider": "pixabay", "views": item.get("views"), "downloads": item.get("downloads")},
                )
            )
        return result

    def _search_images(self, query: SearchQuery) -> list[Material]:
        payload = self.http.get_json(
            f"{API_ROOT}/",
            params={
                "key": self.settings.pixabay_api_key,
                "q": query.text[: self.max_query_chars],
                "per_page": _per_page(query.limit),
                "page": 1,
                "safesearch": "true",
                "image_type": "photo",
                "orientation": "horizontal",
            },
        )
        result: list[Material] = []
        for item in payload.get("hits") or []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            variants = [
                Variant(url=item.get("largeImageURL"), format="jpg", width=item.get("imageWidth"), height=item.get("imageHeight"), label="large"),
                Variant(url=item.get("webformatURL"), format="jpg", width=item.get("webformatWidth"), height=item.get("webformatHeight"), label="web"),
            ]
            variants = [v for v in variants if v.url]
            result.append(
                Material(
                    source=self.name,
                    source_id=str(item["id"]),
                    media_type="image",
                    title=strip_html(item.get("tags") or f"Pixabay image {item['id']}"),
                    page_url=item.get("pageURL") or f"https://pixabay.com/images/id-{item['id']}/",
                    download_url=variants[0].url if variants else None,
                    author=item.get("user"),
                    width=item.get("imageWidth"),
                    height=item.get("imageHeight"),
                    tags=_split_tags(item.get("tags")),
                    license=self.license_info(None),
                    variants=variants,
                    extra={"provider": "pixabay", "views": item.get("views"), "downloads": item.get("downloads")},
                )
            )
        return result

    def license_info(self, material: Material | None) -> License:
        return platform_license("pixabay")


def _per_page(limit: int) -> int:
    return max(3, min(int(limit or 10), 50))


def _split_tags(raw: object) -> list[str]:
    if not raw:
        return []
    return [t.strip() for t in str(raw).split(",") if t.strip()][:10]
