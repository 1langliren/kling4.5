"""HTTP 基础设施：令牌桶限速、指数退避重试、流式下载。

所有网络访问都应经过 `HttpClient`，这样限速、重试与失败原因才能统一。
"""

from __future__ import annotations

import logging
import os
import random
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests

from .errors import HTTPStatusError
from .util import guess_extension, sha256_file

LOGGER = logging.getLogger("materialhub.http")


@dataclass
class RetryPolicy:
    attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 20.0
    retry_statuses: tuple[int, ...] = (429, 500, 502, 503, 504)

    def backoff(self, attempt: int, retry_after: float | None = None) -> float:
        if retry_after is not None:
            return min(max(retry_after, 0.0), self.max_delay)
        delay = self.base_delay * (2 ** (attempt - 1))
        return min(delay, self.max_delay) * (0.8 + random.random() * 0.4)


class RateLimiter:
    """线程安全令牌桶：每秒补充 rate 个令牌，最多积压 burst 个。"""

    def __init__(self, rate: float, burst: int = 1) -> None:
        self.rate = float(rate)
        self.capacity = max(1.0, float(burst))
        self._tokens = self.capacity
        self._updated = time.monotonic()
        self._lock = threading.Lock()

    def acquire(self, tokens: float = 1.0) -> float:
        if self.rate <= 0:
            return 0.0
        waited = 0.0
        while True:
            with self._lock:
                now = time.monotonic()
                self._tokens = min(self.capacity, self._tokens + (now - self._updated) * self.rate)
                self._updated = now
                if self._tokens >= tokens:
                    self._tokens -= tokens
                    return waited
                deficit = tokens - self._tokens
                sleep_for = deficit / self.rate
            time.sleep(sleep_for)
            waited += sleep_for


@dataclass
class DownloadResult:
    path: str
    sha256: str
    size_bytes: int
    content_type: str | None = None
    headers: dict[str, str] = field(default_factory=dict)


class HttpClient:
    def __init__(
        self,
        *,
        source: str,
        timeout: float = 25.0,
        user_agent: str | None = None,
        limiter: RateLimiter | None = None,
        retry: RetryPolicy | None = None,
        session: requests.Session | None = None,
        proxy: str | None = None,
    ) -> None:
        self.source = source
        self.timeout = timeout
        self.user_agent = user_agent
        self.limiter = limiter or RateLimiter(1.0)
        self.retry = retry or RetryPolicy()
        self.proxy = proxy
        self.session = session or requests.Session()
        ua = user_agent or "Mozilla/5.0 (compatible; materialhub/0.1; +https://github.com/)"
        self.session.headers["User-Agent"] = ua
        if proxy:
            self.session.proxies.update({"http": proxy, "https": proxy})

    # ---------- 基础请求 ----------

    def request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        json: Any = None,
        data: Any = None,
        stream: bool = False,
        timeout: float | None = None,
        stage: str = "http",
        retry_statuses: tuple[int, ...] | None = None,
    ) -> requests.Response:
        retry_statuses = retry_statuses or self.retry.retry_statuses
        last_error: Exception | None = None
        attempts = max(1, self.retry.attempts)
        for attempt in range(1, attempts + 1):
            self.limiter.acquire()
            try:
                resp = self.session.request(
                    method,
                    url,
                    params=params,
                    headers=headers,
                    json=json,
                    data=data,
                    stream=stream,
                    timeout=timeout or self.timeout,
                )
            except requests.RequestException as exc:
                last_error = exc
                if attempt >= attempts:
                    break
                time.sleep(self.retry.backoff(attempt))
                continue

            if resp.status_code in retry_statuses and attempt < attempts:
                retry_after = _retry_after(resp)
                resp.close()
                time.sleep(self.retry.backoff(attempt, retry_after))
                continue
            if resp.status_code >= 400:
                body = _safe_body(resp)
                resp.close()
                exc = HTTPStatusError(
                    f"{self.source} 返回 HTTP {resp.status_code}（{url}）",
                    status=resp.status_code,
                    url=url,
                    source=self.source,
                    stage=stage,
                    body=body,
                )
                exc.attempts = attempt  # type: ignore[attr-defined]
                raise exc
            return resp
        message = f"{self.source} 请求失败（{url}）：{last_error}"
        exc = HTTPStatusError(
            message,
            status=0,
            url=url,
            source=self.source,
            stage=stage,
            body=str(last_error) if last_error else None,
        )
        exc.attempts = attempts  # type: ignore[attr-defined]
        raise exc

    def get_json(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        stage: str = "search",
        timeout: float | None = None,
    ) -> Any:
        resp = self.request(
            "GET", url, params=params, headers=headers, stage=stage, timeout=timeout
        )
        try:
            return resp.json()
        except ValueError as exc:
            raise HTTPStatusError(
                f"{self.source} 返回非 JSON 响应（{url}）",
                status=resp.status_code,
                url=url,
                source=self.source,
                stage=stage,
                body=resp.text[:200],
            ) from exc
        finally:
            resp.close()

    def post_json(
        self,
        url: str,
        *,
        payload: Any = None,
        headers: dict[str, str] | None = None,
        stage: str = "search",
        timeout: float | None = None,
    ) -> Any:
        resp = self.request(
            "POST", url, json=payload, headers=headers, stage=stage, timeout=timeout
        )
        try:
            return resp.json()
        except ValueError as exc:
            raise HTTPStatusError(
                f"{self.source} 返回非 JSON 响应（{url}）",
                status=resp.status_code,
                url=url,
                source=self.source,
                stage=stage,
                body=resp.text[:200],
            ) from exc
        finally:
            resp.close()

    # ---------- 下载 ----------

    def download(
        self,
        url: str,
        dest_dir: str | Path,
        *,
        basename: str = "material",
        headers: dict[str, str] | None = None,
        max_bytes: int | None = None,
        chunk_size: int = 1 << 16,
        stage: str = "download",
    ) -> DownloadResult:
        dest_path = Path(dest_dir)
        dest_path.mkdir(parents=True, exist_ok=True)
        resp = self.request("GET", url, headers=headers, stream=True, stage=stage)
        content_type = resp.headers.get("Content-Type")
        ext = guess_extension(url, content_type)
        target = dest_path / f"{basename}{ext}"
        if target.suffix == ".bin" and len(target.stem) > 1:
            target = dest_path / f"{basename}.bin"
        tmp = target.with_name(target.name + ".part")
        total = 0
        try:
            with open(tmp, "wb") as fh:
                for chunk in resp.iter_content(chunk_size=chunk_size):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if max_bytes is not None and total > max_bytes:
                        raise HTTPStatusError(
                            f"{self.source} 素材超过大小上限 {max_bytes} 字节",
                            status=resp.status_code,
                            url=url,
                            source=self.source,
                            stage=stage,
                        )
                    fh.write(chunk)
            os.replace(tmp, target)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
        finally:
            resp.close()
        return DownloadResult(
            path=str(target),
            sha256=sha256_file(target),
            size_bytes=total,
            content_type=content_type,
            headers=dict(resp.headers),
        )


def _retry_after(resp: requests.Response) -> float | None:
    raw = resp.headers.get("Retry-After")
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _safe_body(resp: requests.Response) -> str:
    try:
        return resp.text[:500]
    except Exception:  # pragma: no cover - 极端编码异常
        return ""
