"""限速器：为每次上游请求预留时间片，支持并发下的全局节奏控制。"""

from __future__ import annotations

import asyncio
import random
from time import monotonic


class RateLimiter:
    """在 [min_interval, max_interval] 之间取随机间隔，为请求预留启动时间。

    并发调用时不会串行阻塞：每个请求先预约一个时间片，再睡到自己的时间片。
    """

    def __init__(self, min_interval: float, max_interval: float, rng: random.Random | None = None):
        self._min = max(0.0, float(min_interval))
        self._max = max(self._min, float(max_interval))
        self._rng = rng or random.Random()
        self._next_at = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> float:
        """等待到本次请求允许发出的时刻，返回实际等待秒数。"""
        async with self._lock:
            now = monotonic()
            start_at = max(now, self._next_at)
            self._next_at = start_at + self._rng.uniform(self._min, self._max)
        delay = start_at - monotonic()
        if delay > 0:
            await asyncio.sleep(delay)
            return delay
        return 0.0
