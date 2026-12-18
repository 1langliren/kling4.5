"""Wikimedia Commons（公开 API，无需 Key；需遵守 UA 与署名要求）。"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from ..license import license_from_cc, platform_license
from ..models import Availability, License, Material, SearchQuery, Variant
from ..util import normalize_datetime, parse_duration, strip_html
from .base import BaseAdapter
from .registry import register

API = "https://commons.wikimedia.org/w/api.php"
FILE_PAGE = "https://commons.wikimedia.org/wiki/"

FILETYPE = {"video": "filetype:video", "image": "filetype:bitmap", "audio": "filetype:audio"}
MEDIATYPE = {"VIDEO": "video", "AUDIO": "audio", "BITMAP": "image", "DRAWING": "image"}


@register
class WikimediaAdapter(BaseAdapter):
    name = "wikimedia"
    display_name = "Wikimedia Commons"
    media_types = ("video", "image", "audio")
    preferred_languages = ("zh", "en")
    terms_url = "https://commons.wikimedia.org/wiki/Commons:Licensing"
    max_query_chars = 100

    def availability(self) -> Availability:
        return Availability(available=True, reason="公开 API 无需凭据")

    def search(self, query: SearchQuery) -> list[Material]:
        media_type = query.media_type or "image"
        search_term = f"{query.text[: self.max_query_chars]} {FILETYPE.get(media_type, '')}".strip()
        payload = self.http.get_json(
            API,
            params={
                "action": "query",
                "format": "json",
                "formatversion": 2,
                "generator": "search",
                "gsrsearch": search_term,
                "gsrnamespace": 6,
                "gsrlimit": max(1, min(query.limit, 50)),
                "prop": "imageinfo",
                "iiprop": "url|size|mime|mediatype|extmetadata",
                "iiurlwidth": 1600,
                "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|DateTimeOriginal|ImageDescription|ObjectName",
            },
            headers=self._headers(),
        )
        pages = (payload.get("query") or {}).get("pages") or []
        materials: list[Material] = []
        for page in pages:
            info_list = page.get("imageinfo") or []
            if not info_list:
                continue
            info = info_list[0]
            meta = info.get("extmetadata") or {}
            resolved_type = MEDIATYPE.get(str(info.get("mediatype") or "").upper(), media_type)
            if not self.supports(resolved_type):
                continue
            if query.media_type and resolved_type != query.media_type:
                continue
            variants = _variants(info, resolved_type)
            if not variants:
                continue
            title = strip_html(_meta_value(meta, "ObjectName")) or page.get("title", "Wikimedia file")
            materials.append(
                Material(
                    source=self.name,
                    source_id=str(page.get("pageid") or page.get("title")),
                    media_type=resolved_type,
                    title=title.replace("File:", ""),
                    page_url=FILE_PAGE + quote(str(page.get("title", "")).replace(" ", "_")),
                    download_url=variants[0].url,
                    author=strip_html(_meta_value(meta, "Artist")) or None,
                    published_at=normalize_datetime(_meta_value(meta, "DateTimeOriginal")),
                    duration=parse_duration(info.get("duration")) if resolved_type != "image" else None,
                    width=info.get("width"),
                    height=info.get("height"),
                    tags=_tags(query),
                    license=self._license(meta),
                    variants=variants,
                    description=strip_html(_meta_value(meta, "ImageDescription")) or None,
                    extra={
                        "mime": info.get("mime"),
                        "size_bytes": info.get("size"),
                        "provider": "wikimedia",
                    },
                )
            )
        return materials

    def license_info(self, material: Material | None) -> License:
        if material is not None and material.license and material.license.name != "Unknown":
            return material.license
        return platform_license("wikimedia")

    def _license(self, meta: dict[str, Any]) -> License:
        short = strip_html(_meta_value(meta, "LicenseShortName"))
        url = _meta_value(meta, "LicenseUrl") or None
        parsed = license_from_cc(short, url)
        if parsed is not None:
            return parsed
        fallback = platform_license("wikimedia")
        fallback.note = "文件页未提供可识别的许可字段，需人工核对"
        return fallback

    def _headers(self) -> dict[str, str]:
        # Wikimedia 要求可识别的 User-Agent
        return {"User-Agent": f"materialhub/0.1 ({self.settings.user_agent})", "Accept": "application/json"}


def _variants(info: dict[str, Any], media_type: str) -> list[Variant]:
    url = info.get("url")
    if not url:
        return []
    ext = url.rsplit(".", 1)[-1].lower() if "." in url else None
    fmt = ext if ext and len(ext) <= 5 else info.get("mime", "").split("/")[-1] or None
    variants = [
        Variant(
            url=url,
            format=fmt,
            width=info.get("width"),
            height=info.get("height"),
            size_bytes=info.get("size"),
            label="original",
        )
    ]
    thumb = info.get("thumburl")
    if media_type == "image" and thumb and thumb != url:
        variants.insert(
            0,
            Variant(url=thumb, format="jpg", width=info.get("thumbwidth"), height=info.get("thumbheight"), label="1600px"),
        )
    return variants


def _meta_value(meta: dict[str, Any], key: str) -> str:
    value = (meta.get(key) or {}).get("value")
    return str(value) if value is not None else ""


def _tags(query: SearchQuery) -> list[str]:
    tags = list(query.extra.get("tags") or [])
    tags.extend(["wikimedia commons", "open license"])
    return list(dict.fromkeys(t for t in tags if t))[:10]
