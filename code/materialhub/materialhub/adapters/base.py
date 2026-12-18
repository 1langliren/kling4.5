"""适配器基类与运行上下文。

新增平台只需继承 `BaseAdapter` 并实现 `search()`（可选覆写 `fetch()`），
然后在 `materialhub/adapters/__init__.py` 中导入，或用 entry point 注册。
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, ClassVar

from ..config import Settings
from ..downloader import select_variant
from ..errors import AdapterError, AdapterUnavailable
from ..http import HttpClient, RateLimiter, RetryPolicy
from ..models import Availability, FetchResult, License, Material, SearchQuery
from ..util import safe_filename


class AdapterContext:
    """共享运行上下文：配置 + 每来源一个复用的 HttpClient。"""

    def __init__(self, settings: Settings, *, logger: logging.Logger | None = None) -> None:
        self.settings = settings
        self.logger = logger or logging.getLogger("materialhub")
        self._clients: dict[str, HttpClient] = {}
        self._limiters: dict[str, RateLimiter] = {}

    def limiter(self, source: str) -> RateLimiter:
        if source not in self._limiters:
            self._limiters[source] = RateLimiter(self.settings.rate_limit(source))
        return self._limiters[source]

    def http(
        self,
        source: str,
        *,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> HttpClient:
        client = self._clients.get(source)
        if client is None:
            client = HttpClient(
                source=source,
                timeout=timeout or self.settings.timeout,
                user_agent=self.settings.user_agent,
                limiter=self.limiter(source),
                retry=RetryPolicy(attempts=self.settings.retries),
                proxy=self.settings.proxy,
            )
            for key, value in (headers or {}).items():
                client.session.headers[key] = value
            self._clients[source] = client
        return client


class BaseAdapter(ABC):
    name: ClassVar[str] = "base"
    display_name: ClassVar[str] = "Base"
    media_types: ClassVar[tuple[str, ...]] = ("video",)
    preferred_languages: ClassVar[tuple[str, ...]] = ("zh", "en")
    #: 需要的环境变量（用于可用性提示），如 ("PEXELS_API_KEY",)
    requires_env: ClassVar[tuple[str, ...]] = ()
    terms_url: ClassVar[str | None] = None
    max_query_chars: ClassVar[int] = 100

    def __init__(self, ctx: AdapterContext) -> None:
        self.ctx = ctx
        self.settings = ctx.settings
        self.logger = ctx.logger

    # ---------- 元信息 ----------

    def availability(self) -> Availability:
        return Availability(available=True, reason="就绪")

    @property
    def http(self) -> HttpClient:
        return self.ctx.http(self.name)

    def supports(self, media_type: str | None) -> bool:
        return media_type is None or media_type in self.media_types

    # ---------- 能力 ----------

    @abstractmethod
    def search(self, query: SearchQuery) -> list[Material]:
        """按检索词返回素材列表；不可用时应抛 AdapterUnavailable。"""

    def fetch(
        self,
        material: Material,
        dest_dir: str | Path,
        *,
        quality: str = "best",
        prefer_format: str | None = None,
    ) -> FetchResult:
        """默认实现：按画质选择 variant 后 HTTP 直链下载。"""
        variant = select_variant(material, quality=quality, prefer_format=prefer_format)
        if variant is None:
            raise AdapterError(
                f"{material.uid} 没有可下载地址", source=self.name, stage="download"
            )
        basename = safe_filename(f"{material.source}_{material.source_id}")
        result = self.http.download(
            variant.url,
            dest_dir,
            basename=basename,
            headers=self.settings.download_headers(self.name),
        )
        return FetchResult(
            path=result.path,
            sha256=result.sha256,
            size_bytes=result.size_bytes,
            variant=variant,
            content_type=result.content_type,
        )

    def license_info(self, material: Material) -> License:
        return material.license

    # ---------- 辅助 ----------

    def require_available(self) -> None:
        status = self.availability()
        if not status.available:
            raise AdapterUnavailable(f"{self.display_name} 不可用：{status.reason}")

    @classmethod
    def describe(cls) -> dict[str, Any]:
        return {
            "name": cls.name,
            "display_name": cls.display_name,
            "media_types": list(cls.media_types),
            "languages": list(cls.preferred_languages),
            "requires_env": list(cls.requires_env),
            "terms_url": cls.terms_url,
        }
