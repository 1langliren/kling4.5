"""视频文件下载（可选）。默认不下载，仅采集元数据。"""

from __future__ import annotations

import asyncio
import logging
import random
from pathlib import Path

import httpx


class MediaDownloader:
    def __init__(
        self,
        media_dir: Path,
        *,
        timeout: float,
        max_retries: int,
        max_bytes: int,
        logger: logging.Logger,
    ):
        self.media_dir = media_dir
        self.timeout = timeout
        self.max_retries = max(1, max_retries)
        self.max_bytes = max_bytes
        self.logger = logger
        self._rng = random.Random()
        self.media_dir.mkdir(parents=True, exist_ok=True)

    async def download(self, url: str, work_id: str, suffix: str = ".mp4") -> tuple[str, str]:
        """返回 (相对输出目录的文件路径, 下载状态)。"""
        if not url:
            return "", "skipped"
        target = self.media_dir / f"{work_id}{suffix}"
        if target.is_file() and target.stat().st_size > 0:
            return str(target.relative_to(self.media_dir.parent)), "downloaded"
        temp = target.with_suffix(target.suffix + ".part")

        for attempt in range(1, self.max_retries + 1):
            try:
                await self._stream(url, temp)
            except Exception as exc:  # noqa: BLE001 - 下载失败不应中断整批采集
                self.logger.warning(
                    "视频下载失败 %s（第 %s/%s 次）: %s", work_id, attempt, self.max_retries, exc
                )
                temp.unlink(missing_ok=True)
                if attempt < self.max_retries:
                    await asyncio.sleep(2 * attempt + self._rng.uniform(0, 1))
                continue
            temp.replace(target)
            self.logger.info("视频已下载: %s", target)
            return str(target.relative_to(self.media_dir.parent)), "downloaded"
        return "", "failed"

    async def _stream(self, url: str, temp: Path) -> None:
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            async with client.stream("GET", url) as response:
                response.raise_for_status()
                declared = response.headers.get("content-length")
                if declared and int(declared) > self.max_bytes:
                    raise ValueError(f"文件大小 {declared} 超过限制 {self.max_bytes}")
                written = 0
                with temp.open("wb") as handle:
                    async for chunk in response.aiter_bytes(65536):
                        written += len(chunk)
                        if written > self.max_bytes:
                            raise ValueError(f"下载内容超过限制 {self.max_bytes} 字节")
                        handle.write(chunk)
                if written == 0:
                    raise ValueError("下载内容为空")
