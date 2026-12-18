"""Internet Archive（公开检索 API，无需 Key）。"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from ..license import license_from_url, platform_license
from ..models import Availability, License, Material, SearchQuery, Variant
from ..util import normalize_datetime, parse_duration, strip_html
from .base import BaseAdapter
from .registry import register

SEARCH_API = "https://archive.org/advancedsearch.php"
META_API = "https://archive.org/metadata"
DOWNLOAD = "https://archive.org/download"

MEDIATYPE_FILTER = {"video": "movies", "audio": "audio", "image": "image"}
FORMAT_HINTS = {
    "video": ("mpeg4", "h.264", "mp4", "ogg video", "webm", "matroska"),
    "image": ("jpeg", "jpg", "png", "tiff"),
    "audio": ("vbr mp3", "mp3", "ogg vorbis", "flac", "wav"),
}
EXT_HINTS = {
    "video": (".mp4", ".webm", ".ogv", ".mkv", ".mov"),
    "image": (".jpg", ".jpeg", ".png"),
    "audio": (".mp3", ".ogg", ".flac", ".wav", ".m4a"),
}


@register
class InternetArchiveAdapter(BaseAdapter):
    name = "internet_archive"
    display_name = "Internet Archive"
    media_types = ("video", "image", "audio")
    preferred_languages = ("en", "zh")
    terms_url = "https://archive.org/about/terms.php"
    max_query_chars = 100

    def availability(self) -> Availability:
        return Availability(available=True, reason="公开 API 无需凭据")

    def search(self, query: SearchQuery) -> list[Material]:
        media_type = query.media_type or "video"
        mediatype = MEDIATYPE_FILTER.get(media_type)
        if not mediatype:
            return []
        text = _lucene_escape(query.text[: self.max_query_chars])
        payload = self.http.get_json(
            SEARCH_API,
            params={
                "q": f'(title:("{text}") OR description:("{text}") OR subject:("{text}")) AND mediatype:{mediatype}',
                "fl[]": [
                    "identifier",
                    "title",
                    "creator",
                    "date",
                    "description",
                    "licenseurl",
                    "subject",
                    "mediatype",
                    "downloads",
                ],
                "rows": max(1, min(query.limit, 50)),
                "page": 1,
                "output": "json",
                "sort[]": "downloads desc",
            },
            headers={"Accept": "application/json"},
            stage="search",
        )
        docs = ((payload.get("response") or {}).get("docs")) or []
        materials: list[Material] = []
        for doc in docs:
            identifier = doc.get("identifier")
            if not identifier:
                continue
            try:
                meta = self.http.get_json(f"{META_API}/{quote(str(identifier))}", stage="detail")
            except Exception as exc:  # 单条详情失败不影响整体检索
                self.logger.warning("Internet Archive 条目 %s 元数据获取失败：%s", identifier, exc)
                continue
            material = self._to_material(doc, meta or {}, media_type)
            if material is not None:
                materials.append(material)
        return materials

    def _to_material(self, doc: dict[str, Any], meta: dict[str, Any], media_type: str) -> Material | None:
        identifier = str(doc.get("identifier"))
        metadata = meta.get("metadata") or {}
        files = meta.get("files") or []
        variants = _pick_files(files, media_type, identifier)
        if not variants:
            return None
        info = metadata or doc
        creator = info.get("creator")
        if isinstance(creator, list):
            creator = ", ".join(str(c) for c in creator[:3])
        subject = info.get("subject")
        if isinstance(subject, list):
            tags = [str(s) for s in subject[:8]]
        elif subject:
            tags = [t.strip() for t in str(subject).split(";") if t.strip()][:8]
        else:
            tags = []
        tags.append("internet archive")
        published = normalize_datetime(_first(info.get("date"), doc.get("date"), info.get("publicdate")))
        best = variants[0]
        return Material(
            source=self.name,
            source_id=identifier,
            media_type=media_type,
            title=strip_html(str(info.get("title") or identifier)),
            page_url=f"https://archive.org/details/{quote(identifier)}",
            download_url=best.url,
            author=str(creator) if creator else None,
            published_at=published,
            duration=parse_duration(info.get("length")),
            width=best.width,
            height=best.height,
            tags=list(dict.fromkeys(tags))[:10],
            license=self._license(info, doc),
            variants=variants,
            description=strip_html(str(info.get("description") or "")) or None,
            extra={"downloads": doc.get("downloads"), "provider": "internet_archive"},
        )

    def _license(self, info: dict[str, Any], doc: dict[str, Any]) -> License:
        url = _first(info.get("licenseurl"), doc.get("licenseurl"))
        if url:
            return license_from_url(str(url))
        rights = info.get("rights")
        if rights:
            fallback = platform_license("internet_archive")
            fallback.name = f"Internet Archive：{strip_html(str(rights))[:120]}"
            return fallback
        return platform_license("internet_archive")

    def license_info(self, material: Material | None) -> License:
        return material.license if material is not None else platform_license("internet_archive")


def _pick_files(files: list[dict[str, Any]], media_type: str, identifier: str) -> list[Variant]:
    hints = FORMAT_HINTS.get(media_type, ())
    extensions = EXT_HINTS.get(media_type, ())
    candidates: list[tuple[int, Variant]] = []
    for file in files:
        name = str(file.get("name") or "")
        fmt = str(file.get("format") or "").lower()
        lowered = name.lower()
        if lowered.endswith((".torrent", ".xml", ".sqlite", ".zip", ".gz")):
            continue
        format_rank = next((index for index, hint in enumerate(hints) if hint in fmt), None)
        ext_rank = next((index for index, ext in enumerate(extensions) if lowered.endswith(ext)), None)
        rank = format_rank if format_rank is not None else ext_rank
        if rank is None:
            continue
        try:
            size = int(file.get("size") or 0) or None
        except (TypeError, ValueError):
            size = None
        candidates.append(
            (
                rank,
                Variant(
                    url=f"{DOWNLOAD}/{quote(identifier)}/{quote(name)}",
                    format=lowered.rsplit(".", 1)[-1] if "." in lowered else (fmt or None),
                    width=_int(file.get("width")),
                    height=_int(file.get("height")),
                    size_bytes=size,
                    label=fmt or None,
                ),
            )
        )
    candidates.sort(key=lambda item: (item[0], -(item[1].size_bytes or 0)))
    return [variant for _rank, variant in candidates[:6]]


def _lucene_escape(text: str) -> str:
    for char in '\\/:*?"<>|()[]{}~^':
        text = text.replace(char, " ")
    return " ".join(text.split())


def _first(*values: Any) -> Any:
    for value in values:
        if value:
            return value
    return None


def _int(value: Any) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None
