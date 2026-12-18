"""抖音：封装 DouK-Downloader（TikTokDownloader 5.8）自带 FastAPI。

需要本地/内网先运行 DouK-Downloader，并通过环境变量注入：
  DOUK_BASE_URL=http://127.0.0.1:8000
  DOUK_COOKIE="ttwid=...; passport_csrf_token=..."   # 必需，需自行从浏览器获取
  DOUK_API_TOKEN=...                                  # 若服务端开启了鉴权

不绕过登录、验证码或平台风控：Cookie 失效时直接失败并记录原因。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

from ..downloader import select_variant
from ..errors import AdapterError
from ..license import platform_license
from ..models import Availability, FetchResult, License, Material, SearchQuery, Variant
from ..util import from_timestamp, parse_duration, strip_html
from .base import BaseAdapter
from .registry import register

DEFAULT_ENDPOINTS = {
    "search": "/douyin/search/general",
    "detail": "/douyin/detail",
    "comment": "/douyin/comment",
    "share": "/douyin/share",
    "account": "/douyin/account",
}


@register
class DouyinAdapter(BaseAdapter):
    name = "douyin"
    display_name = "抖音（DouK-Downloader）"
    media_types = ("video", "image")
    preferred_languages = ("zh",)
    requires_env = ("DOUK_BASE_URL", "DOUK_COOKIE")
    terms_url = "https://www.douyin.com/draft/douyin_agreement/douyin_agreement_user.html"
    max_query_chars = 40

    # ---------- 可用性 ----------

    def availability(self) -> Availability:
        if not self.settings.douk_base_url:
            return Availability(
                available=False,
                reason="未配置 DOUK_BASE_URL",
                hint="先运行 DouK-Downloader，然后 export DOUK_BASE_URL=http://127.0.0.1:8000",
            )
        if not self.settings.douk_cookie:
            return Availability(
                available=False,
                reason="未配置 DOUK_COOKIE（抖音检索必需）",
                hint="export DOUK_COOKIE='<浏览器复制的 Cookie>'（请遵守平台条款）",
            )
        return Availability(available=True, reason="就绪（依赖本地 DouK-Downloader）")

    # ---------- 检索 ----------

    def search(self, query: SearchQuery) -> list[Material]:
        self.require_available()
        payload = self._post(
            "search",
            {
                "keyword": query.text[: self.max_query_chars],
                "offset": 0,
                "count": max(1, min(query.limit, 30)),
                "sort_type": "0",
                "publish_time": "0",
                "filter_duration": "0",
                "search_id": "",
            },
            stage="search",
        )
        materials: list[Material] = []
        for item in _iter_items(payload):
            materials.extend(self._to_materials(item, query))
        return materials

    def _to_materials(self, item: dict[str, Any], query: SearchQuery) -> list[Material]:
        aweme_id = str(item.get("aweme_id") or item.get("awemeId") or "").strip()
        if not aweme_id:
            return []
        desc = strip_html(item.get("desc")) or f"抖音素材 {aweme_id}"
        author = item.get("author") or {}
        tags = [
            str(extra.get("hashtag_name"))
            for extra in item.get("text_extra") or []
            if extra.get("hashtag_name")
        ]
        tags.extend(query.extra.get("tags") or [])
        published = from_timestamp(item.get("create_time"))
        statistics = item.get("statistics") or {}
        images = item.get("images") or []
        if images:
            materials: list[Material] = []
            for index, image in enumerate(images):
                urls = [u for u in (image.get("url_list") or []) if u]
                if not urls:
                    continue
                material = Material(
                    source=self.name,
                    source_id=f"{aweme_id}_{index}",
                    media_type="image",
                    title=f"{desc}（图{index + 1}）",
                    page_url=f"https://www.douyin.com/note/{aweme_id}?image_index={index + 1}",
                    download_url=urls[-1],
                    author=author.get("nickname"),
                    published_at=published,
                    tags=list(dict.fromkeys(tags))[:10],
                    license=self.license_info(None),
                    variants=[Variant(url=urls[-1], format="jpg", label=f"image-{index + 1}")],
                    extra={
                        "aweme_id": aweme_id,
                        "author_id": author.get("uid") or author.get("sec_uid"),
                        "statistics": statistics,
                        "provider": "douyin",
                    },
                )
                materials.append(material)
            return materials

        video = item.get("video") or {}
        variants = _video_variants(video)
        if not variants and item.get("download_url"):
            variants = [Variant(url=str(item["download_url"]))]
        cover_urls = ((video.get("cover") or {}).get("url_list")) or []
        duration = parse_duration(video.get("duration") or item.get("duration"))
        if duration and duration > 600:  # 抖音返回毫秒
            duration = duration / 1000.0
        return [
            Material(
                source=self.name,
                source_id=aweme_id,
                media_type="video",
                title=desc,
                page_url=f"https://www.douyin.com/video/{aweme_id}",
                download_url=variants[0].url if variants else None,
                author=author.get("nickname"),
                published_at=published,
                duration=duration,
                width=variants[0].width if variants else video.get("width"),
                height=variants[0].height if variants else video.get("height"),
                tags=list(dict.fromkeys(tags))[:10],
                license=self.license_info(None),
                variants=variants,
                description=desc[:500],
                extra={
                    "aweme_id": aweme_id,
                    "author_id": author.get("uid") or author.get("sec_uid"),
                    "cover": cover_urls[0] if cover_urls else None,
                    "statistics": statistics,
                    "music": ((item.get("music") or {}).get("title")),
                    "provider": "douyin",
                },
            )
        ]

    # ---------- 下载 ----------

    def fetch(
        self,
        material: Material,
        dest_dir: str | Path,
        *,
        quality: str = "best",
        prefer_format: str | None = None,
    ) -> FetchResult:
        self.require_available()
        try:
            return super().fetch(material, dest_dir, quality=quality, prefer_format=prefer_format)
        except AdapterError as first_error:
            # 抖音 CDN 链接有有效期：失败时用 detail 接口刷新一次
            aweme_id = str(material.extra.get("aweme_id") or material.source_id).split("_")[0]
            refreshed = self._refresh(aweme_id, material)
            if refreshed is None:
                raise first_error
            self.logger.info("抖音链接已刷新，重试下载 %s", material.uid)
            return super().fetch(material, dest_dir, quality=quality, prefer_format=prefer_format)

    def _refresh(self, aweme_id: str, material: Material) -> Variant | None:
        try:
            payload = self._post("detail", {"aweme_id": aweme_id}, stage="detail")
        except AdapterError:
            return None
        for item in _iter_items(payload):
            for candidate in self._to_materials(item, SearchQuery(text="", limit=1)):
                if candidate.source_id == material.source_id or candidate.source_id == aweme_id:
                    if candidate.variants:
                        material.variants = candidate.variants
                        material.download_url = candidate.download_url
                        material.width = candidate.width or material.width
                        material.height = candidate.height or material.height
                        return select_variant(material)
        return None

    # ---------- 其余 DouK 接口 ----------

    def detail(self, aweme_id: str) -> dict[str, Any]:
        """原始详情（含无水印地址）。"""
        return self._post("detail", {"aweme_id": aweme_id}, stage="detail")

    def comments(self, aweme_id: str, *, cursor: int = 0, count: int = 20) -> dict[str, Any]:
        return self._post(
            "comment", {"aweme_id": aweme_id, "cursor": cursor, "count": count}, stage="comment"
        )

    def account(self, sec_user_id: str) -> dict[str, Any]:
        return self._post("account", {"sec_user_id": sec_user_id}, stage="account")

    def share(self, share_url: str) -> dict[str, Any]:
        return self._post("share", {"share_url": share_url}, stage="share")

    # ---------- HTTP ----------

    def _post(self, endpoint: str, payload: dict[str, Any], *, stage: str) -> dict[str, Any]:
        base = (self.settings.douk_base_url or "").rstrip("/")
        path = DEFAULT_ENDPOINTS[endpoint]
        body = dict(payload)
        body.setdefault("cookie", self.settings.douk_cookie)
        result = self.http.post_json(
            f"{base}{path}", payload=body, headers=self._headers(), stage=stage
        )
        if not isinstance(result, dict):
            raise AdapterError(
                f"DouK 返回格式异常：{str(result)[:200]}", source=self.name, stage=stage
            )
        code = result.get("code", 0)
        if code not in (0, 200, "0", "200", None):
            raise AdapterError(
                f"DouK 返回错误 code={code} message={result.get('message') or result.get('msg')}",
                source=self.name,
                stage=stage,
            )
        return result

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Referer": "https://www.douyin.com/",
        }
        if self.settings.douk_cookie:
            headers["Cookie"] = self.settings.douk_cookie
        token = getattr(self.settings, "douk_token", None)
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def license_info(self, material: Material | None) -> License:
        return platform_license("douyin")


# ---------- 解析辅助 ----------


def _unwrap(node: Any) -> Any:
    while isinstance(node, dict):
        for key in ("aweme_info", "aweme_detail", "aweme"):
            if isinstance(node.get(key), dict):
                node = node[key]
                break
        else:
            return node
    return node


def _iter_items(payload: Any) -> Iterator[dict[str, Any]]:
    node = _unwrap(payload)
    if isinstance(node, list):
        for child in node:
            yield from _iter_items(child)
        return
    if not isinstance(node, dict):
        return
    if node.get("aweme_id") or ("desc" in node and ("video" in node or "images" in node)):
        yield node
        return
    for key in ("data", "aweme_list", "list", "items", "results", "cards"):
        if key in node:
            yield from _iter_items(node[key])


def _video_variants(video: dict[str, Any]) -> list[Variant]:
    variants: list[Variant] = []
    seen: set[str] = set()

    def add(url: str | None, *, label: str | None = None, width: Any = None, height: Any = None, size: Any = None) -> None:
        if not url or url in seen:
            return
        seen.add(url)
        variants.append(
            Variant(
                url=url,
                format="mp4",
                width=_int(width),
                height=_int(height),
                size_bytes=_int(size),
                label=label,
            )
        )

    for rate in video.get("bit_rate") or []:
        addr = rate.get("play_addr") or {}
        urls = addr.get("url_list") or []
        if urls:
            add(
                urls[0],
                label=str(rate.get("gear_name") or "bit_rate"),
                width=addr.get("width") or rate.get("width"),
                height=addr.get("height") or rate.get("height"),
                size=rate.get("data_size"),
            )
    for key in ("play_addr", "download_addr", "play_addr_h264"):
        addr = video.get(key) or {}
        urls = addr.get("url_list") or []
        if urls:
            add(
                urls[0],
                label=key,
                width=addr.get("width"),
                height=addr.get("height"),
                size=addr.get("data_size"),
            )
    return variants


def _int(value: Any) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None
