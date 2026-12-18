"""哔哩哔哩：公开检索 API（WBI 签名）+ yt-dlp 下载。"""

from __future__ import annotations

import hashlib
import threading
import time
from http.cookiejar import Cookie, MozillaCookieJar
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

from ..errors import AdapterError, AdapterUnavailable
from ..license import platform_license
from ..models import Availability, FetchResult, License, Material, SearchQuery, Variant
from ..util import from_timestamp, parse_duration, safe_filename, sha256_file, strip_html
from . import _ytdlp
from .base import BaseAdapter
from .registry import register

SEARCH_API = "https://api.bilibili.com/x/web-interface/wbi/search/type"
NAV_API = "https://api.bilibili.com/x/web-interface/nav"
SPI_API = "https://api.bilibili.com/x/frontend/finger/spi"

# WBI mixinKey 混淆表（平台前端固定表）
MIXIN_TABLE = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40, 61,
    26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36,
    20, 34, 44, 52,
]


@register
class BilibiliAdapter(BaseAdapter):
    name = "bilibili"
    display_name = "哔哩哔哩"
    media_types = ("video", "audio")
    preferred_languages = ("zh", "en")
    requires_env = ("BILIBILI_COOKIE（可选）",)
    terms_url = "https://www.bilibili.com/blackboard/protocal.html"
    max_query_chars = 60

    def __init__(self, ctx: Any) -> None:
        super().__init__(ctx)
        self._wbi: tuple[str, float] | None = None
        self._anon_cookie: str | None = None
        self._lock = threading.Lock()

    def availability(self) -> Availability:
        return Availability(
            available=True,
            reason="公开检索接口；未配置 Cookie，可能触发风控",
            hint="export BILIBILI_COOKIE='SESSDATA=...' 可提升稳定性；下载需要 yt-dlp",
        )

    # ---------- 检索 ----------

    def search(self, query: SearchQuery) -> list[Material]:
        limit = max(1, min(query.limit, 50))
        keyword = query.text[: self.max_query_chars]
        payload = self._search_payload(keyword, limit)
        data = payload.get("data") or {}
        items = data.get("result") or []
        if not items and data.get("v_voucher"):
            # 软风控：刷新匿名 buvid 并降速重试一次；仍失败则如实报错，不做绕过
            self.logger.warning("B站返回 v_voucher，刷新匿名凭据后重试一次")
            self._anon_cookie = None
            time.sleep(2.0)
            payload = self._search_payload(keyword, limit)
            data = payload.get("data") or {}
            items = data.get("result") or []
            if not items and data.get("v_voucher"):
                raise AdapterError(
                    "B站返回风控凭证 v_voucher（未返回结果）。请配置 BILIBILI_COOKIE 或稍后重试",
                    source=self.name,
                    stage="search",
                )
        materials: list[Material] = []
        for item in items:
            if not isinstance(item, dict) or not item.get("bvid"):
                continue
            materials.append(self._to_material(item, query))
        return materials

    def _search_payload(self, keyword: str, limit: int) -> dict[str, Any]:
        params = sign_wbi(
            {
                "search_type": "video",
                "keyword": keyword,
                "page": 1,
                "page_size": limit,
                "order": "totalrank",
            },
            self._mixin_key(),
        )
        payload = self.http.get_json(
            SEARCH_API, params=params, headers=self._headers(), stage="search"
        )
        code = payload.get("code")
        if code != 0:
            hint = "（触发风控，建议配置 BILIBILI_COOKIE 或降低频率）" if code in (-412, 412) else ""
            raise AdapterError(
                f"B站检索失败 code={code} message={payload.get('message')}{hint}",
                source=self.name,
                stage="search",
            )
        return payload

    def _to_material(self, item: dict[str, Any], query: SearchQuery) -> Material:
        bvid = item["bvid"]
        pic = item.get("pic") or ""
        if pic.startswith("//"):
            pic = "https:" + pic
        tags = [t.strip() for t in str(item.get("tag") or "").split(",") if t.strip()]
        tags.extend(query.extra.get("tags") or [])
        return Material(
            source=self.name,
            source_id=bvid,
            media_type="video",
            title=strip_html(item.get("title")),
            page_url=f"https://www.bilibili.com/video/{bvid}",
            download_url=None,
            author=item.get("author"),
            published_at=from_timestamp(item.get("pubdate")),
            duration=parse_duration(item.get("duration")),
            tags=list(dict.fromkeys(tags))[:10],
            license=self.license_info(None),
            variants=[Variant(url=f"https://www.bilibili.com/video/{bvid}", label="yt-dlp")],
            description=strip_html(str(item.get("description") or "")) or None,
            extra={
                "cover": pic,
                "play": item.get("play"),
                "danmaku": item.get("video_review"),
                "favorites": item.get("favorites"),
                "type_name": item.get("typename"),
                "provider": "bilibili",
            },
        )

    def fetch(
        self,
        material: Material,
        dest_dir: str | Path,
        *,
        quality: str = "best",
        prefer_format: str | None = None,
    ) -> FetchResult:
        try:
            path, _info = _ytdlp.download(
                material.page_url,
                dest_dir,
                quality=quality,
                prefer_format=prefer_format,
                cookies_file=self._cookie_file(),
                proxy=self.settings.proxy,
                referer="https://www.bilibili.com/",
                basename=safe_filename(f"bilibili_{material.source_id}"),
            )
        except AdapterUnavailable:
            raise
        return FetchResult(
            path=path,
            sha256=sha256_file(path),
            size_bytes=Path(path).stat().st_size,
            variant=Variant(url=material.page_url, label="yt-dlp"),
        )

    # ---------- WBI ----------

    def _headers(self) -> dict[str, str]:
        headers = {
            "Referer": "https://search.bilibili.com/",
            "Origin": "https://www.bilibili.com",
            "Accept": "application/json",
        }
        cookie = "; ".join(part for part in (self.settings.bilibili_cookie, self._ensure_anon_cookie()) if part)
        if cookie:
            headers["Cookie"] = cookie
        return headers

    def _ensure_anon_cookie(self) -> str | None:
        """未登录也需要 buvid3/buvid4 才不会被下风控凭证；这是官网匿名访问的常规行为。"""
        if self._anon_cookie is not None:
            return self._anon_cookie
        try:
            payload = self.http.get_json(SPI_API, headers={"Accept": "application/json"}, stage="spi")
            data = payload.get("data") or {}
            b3, b4 = data.get("b_3"), data.get("b_4")
            if b3 and b4:
                self._anon_cookie = f"buvid3={b3}; buvid4={b4}"
        except Exception as exc:  # 拿不到就退回无 Cookie 的公开访问
            self.logger.debug("B站匿名 buvid 获取失败：%s", exc)
            self._anon_cookie = ""
        return self._anon_cookie or None

    def _mixin_key(self) -> str:
        with self._lock:
            if self._wbi and time.time() - self._wbi[1] < 1800:
                return self._wbi[0]
            payload = self.http.get_json(NAV_API, headers=self._headers(), stage="wbi")
            wbi_img = (payload.get("data") or {}).get("wbi_img") or {}
            img_url = str(wbi_img.get("img_url") or "")
            sub_url = str(wbi_img.get("sub_url") or "")
            if not img_url or not sub_url:
                raise AdapterError("B站 WBI 密钥获取失败（nav 接口未返回 wbi_img）", source=self.name, stage="wbi")
            key = mixin_key(img_url, sub_url)
            self._wbi = (key, time.time())
            return key

    def _cookie_file(self) -> str | None:
        """把 BILIBILI_COOKIE 字符串转成 yt-dlp 可用的 Netscape cookie 文件。"""
        raw = self.settings.bilibili_cookie
        if not raw:
            return None
        existing = Path(raw)
        if existing.is_file():
            return str(existing)
        self.settings.cache_dir.mkdir(parents=True, exist_ok=True)
        jar_path = self.settings.cache_dir / "bilibili_cookies.txt"
        jar = MozillaCookieJar(str(jar_path))
        for part in raw.split(";"):
            name, sep, value = part.strip().partition("=")
            if not sep or not name:
                continue
            jar.set_cookie(
                Cookie(
                    0, name, value.strip(), None, False, ".bilibili.com", True, True, "/",
                    True, False, None, False, None, None, {},
                )
            )
        jar.save(ignore_discard=True, ignore_expires=True)
        return str(jar_path)

    def license_info(self, material: Material | None) -> License:
        return platform_license("bilibili")


def mixin_key(img_url: str, sub_url: str) -> str:
    raw = _key_of(img_url) + _key_of(sub_url)
    return "".join(raw[index] for index in MIXIN_TABLE if index < len(raw))[:32]


def _key_of(url: str) -> str:
    return url.rsplit("/", 1)[-1].split(".")[0]


def sign_wbi(params: dict[str, Any], key: str, *, timestamp: int | None = None) -> dict[str, Any]:
    signed = dict(params)
    signed["wts"] = int(timestamp if timestamp is not None else time.time())
    query = urlencode(sorted(signed.items()), quote_via=quote)
    signed["w_rid"] = hashlib.md5((query + key).encode("utf-8")).hexdigest()
    return signed
