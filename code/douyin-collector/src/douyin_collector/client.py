"""上游 DouK-Downloader Web API 客户端。

只依赖其公开的 HTTP 接口，不在本进程导入上游代码；接口路径见上游
`src/application/main_server.py`（5.x 版本）。
"""

from __future__ import annotations

import asyncio
import logging
import random
from time import monotonic

import httpx

from .errors import (
    UpstreamDataError,
    UpstreamError,
    UpstreamHTTPError,
    UpstreamUnavailable,
)
from .limiter import RateLimiter
from .logging_setup import redact

RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}


class UpstreamClient:
    def __init__(
        self,
        base_url: str,
        *,
        timeout: float,
        max_retries: int,
        limiter: RateLimiter,
        logger: logging.Logger,
        backoff_base: float = 2.0,
        token: str = "",
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.max_retries = max(1, int(max_retries))
        self.limiter = limiter
        self.logger = logger
        self.backoff_base = max(0.1, float(backoff_base))
        self._rng = random.Random()
        headers = {"Accept": "application/json"}
        if token:
            headers["token"] = token
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            headers=headers,
            transport=transport,
        )

    async def __aenter__(self) -> UpstreamClient:
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self.close()

    async def close(self) -> None:
        await self._client.aclose()

    async def health(self) -> bool:
        try:
            response = await self._client.get("/token")
        except httpx.HTTPError:
            return False
        return response.status_code == 200

    async def _post(self, path: str, payload: dict) -> dict:
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            waited = await self.limiter.acquire()
            started = monotonic()
            try:
                response = await self._client.post(path, json=payload)
            except httpx.HTTPError as exc:
                last_error = UpstreamUnavailable(f"请求 {path} 失败: {type(exc).__name__}: {exc}")
                self.logger.warning(
                    "上游请求异常（第 %s/%s 次）%s: %s", attempt, self.max_retries, path, exc
                )
            else:
                elapsed = monotonic() - started
                self.logger.info(
                    "上游请求 %s -> HTTP %s（%.2fs，限速等待 %.2fs）",
                    path,
                    response.status_code,
                    elapsed,
                    waited,
                )
                self.logger.debug("请求参数: %s", redact(payload))
                if response.status_code in RETRY_STATUS:
                    last_error = UpstreamHTTPError(
                        response.status_code, self._body_snippet(response)
                    )
                    self.logger.warning(
                        "上游返回可重试状态码 %s（第 %s/%s 次）",
                        response.status_code,
                        attempt,
                        self.max_retries,
                    )
                elif response.status_code >= 400:
                    raise UpstreamHTTPError(response.status_code, self._body_snippet(response))
                else:
                    return self._parse(path, response)

            if attempt < self.max_retries:
                delay = self.backoff_base * (2 ** (attempt - 1)) + self._rng.uniform(0, 0.5)
                self.logger.info("将在 %.1fs 后重试", delay)
                await asyncio.sleep(delay)

        assert last_error is not None
        raise last_error

    @staticmethod
    def _body_snippet(response: httpx.Response) -> str:
        text = response.text
        return text[:200].replace("\n", " ")

    def _parse(self, path: str, response: httpx.Response) -> dict:
        try:
            body = response.json()
        except ValueError as exc:
            raise UpstreamError(f"{path} 返回内容不是 JSON: {exc}") from exc
        if not isinstance(body, dict):
            raise UpstreamError(f"{path} 返回结构异常: {type(body).__name__}")
        message = str(body.get("message") or "").strip()
        if "url" in body and "data" not in body:
            return body
        if body.get("data") is None:
            raise UpstreamDataError(message or "上游未返回数据（可能是 Cookie 失效、未登录或触发风控）")
        return body

    async def search_general(
        self,
        keyword: str,
        *,
        pages: int,
        count: int,
        sort_type: int = 0,
        publish_time: int = 0,
        content_type: int = 0,
    ) -> list[dict]:
        body = await self._post(
            "/douyin/search/general",
            {
                "keyword": keyword,
                "pages": pages,
                "count": count,
                "sort_type": sort_type,
                "publish_time": publish_time,
                "content_type": content_type,
            },
        )
        return self._as_list(body)

    async def search_video(
        self,
        keyword: str,
        *,
        pages: int,
        count: int,
        sort_type: int = 0,
        publish_time: int = 0,
    ) -> list[dict]:
        body = await self._post(
            "/douyin/search/video",
            {
                "keyword": keyword,
                "pages": pages,
                "count": count,
                "sort_type": sort_type,
                "publish_time": publish_time,
            },
        )
        return self._as_list(body)

    async def account(
        self,
        sec_user_id: str,
        *,
        tab: str = "post",
        pages: int = 1,
        count: int = 10,
    ) -> list[dict]:
        body = await self._post(
            "/douyin/account",
            {"sec_user_id": sec_user_id, "tab": tab, "pages": pages, "count": count},
        )
        return self._as_list(body)

    async def detail(self, detail_id: str) -> dict:
        body = await self._post("/douyin/detail", {"detail_id": detail_id})
        data = body.get("data")
        if isinstance(data, list):
            data = data[0] if data else None
        if not isinstance(data, dict):
            raise UpstreamDataError("作品详情为空")
        return data

    async def comments(
        self,
        detail_id: str,
        *,
        pages: int = 1,
        count: int = 20,
        reply: bool = False,
    ) -> list[dict]:
        body = await self._post(
            "/douyin/comment",
            {"detail_id": detail_id, "pages": pages, "count": count, "reply": reply},
        )
        return self._as_list(body)

    async def resolve_share_url(self, text: str) -> str:
        body = await self._post("/douyin/share", {"text": text})
        url = body.get("url")
        if not url:
            raise UpstreamDataError(str(body.get("message") or "分享链接解析失败"))
        return str(url)

    @staticmethod
    def _as_list(body: dict) -> list[dict]:
        data = body.get("data")
        if data is None:
            return []
        if isinstance(data, dict):
            return [data]
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        raise UpstreamError(f"上游返回的 data 类型异常: {type(data).__name__}")
