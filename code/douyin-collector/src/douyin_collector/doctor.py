"""doctor：检查运行前置条件，不发起任何采集请求。"""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import httpx

from .config import Config
from .upstream import UpstreamServer

OK = "[ OK ]"
WARN = "[WARN]"
FAIL = "[FAIL]"


def _cookie_state(cookie: str) -> tuple[str, str]:
    if not cookie:
        return WARN, "未提供 Cookie（DOUYIN_COOKIE），真实采集会返回未登录错误"
    markers = [name for name in ("sessionid", "sessionid_ss", "ttwid", "msToken") if name in cookie]
    return OK, f"已提供（长度 {len(cookie)}，包含标记: {', '.join(markers) or '无'}）"


async def _server_state(config: Config, logger) -> tuple[str, str]:
    if not config.external_server:
        return OK, f"托管模式，采集时自动启动 {config.server_url}"
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{config.server_url}/token")
        if response.status_code == 200:
            return OK, f"外部上游可访问: {config.server_url}"
        return FAIL, f"{config.server_url}/token 返回 HTTP {response.status_code}"
    except httpx.HTTPError as exc:
        return FAIL, f"无法访问 {config.server_url}: {exc}"


def run_doctor(config: Config, logger) -> int:
    rows: list[tuple[str, str, str]] = []
    rows.append((OK, "配置文件", str(config.source) if config.source else "未使用配置文件（默认值 + 环境变量）"))

    if config.external_server:
        rows.append((OK, "上游模式", f"外部服务 {config.server_url}"))
    else:
        try:
            home = Path(config.upstream.home).expanduser().resolve()
            missing = [name for name in ("main.py", "src/application/main_server.py") if not (home / name).is_file()]
            if missing:
                rows.append((FAIL, "上游目录", f"{home} 缺少 {', '.join(missing)}"))
            else:
                version = UpstreamServer.upstream_version(home)
                rows.append((OK, "上游目录", f"{home}（DouK-Downloader {version}）"))
                python = UpstreamServer(config, logger).python_executable(home)
                rows.append((OK, "上游解释器", python))
                ok, detail = UpstreamServer.check_dependencies(python)
                rows.append((OK if ok else FAIL, "上游依赖", "fastapi/uvicorn/curl_cffi/aiosqlite 等可导入" if ok else detail))
        except Exception as exc:  # noqa: BLE001 - doctor 只负责展示
            rows.append((FAIL, "上游目录", str(exc)))

    cookie_status, cookie_detail = _cookie_state(config.cookie())
    rows.append((cookie_status, "Cookie", cookie_detail))
    rows.append(_server_state_sync(config, logger))

    try:
        out_dir = config.out_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        probe = out_dir / ".write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        free = shutil.disk_usage(out_dir).free / (1024**3)
        rows.append((OK, "输出目录", f"{out_dir}（剩余 {free:.1f} GiB）"))
    except OSError as exc:
        rows.append((FAIL, "输出目录", f"{config.out_dir} 不可写: {exc.strerror}"))

    rows.append((OK, "限速", f"间隔 {config.request.min_interval}-{config.request.max_interval}s，并发 {config.request.concurrency}，重试 {config.request.max_retries} 次"))
    rows.append((OK, "单次上限", f"最多 {config.collect.max_items} 条作品 / {config.collect.max_pages} 页"))

    print("\n运行前置条件检查：")
    for status, name, detail in rows:
        print(f"{status} {name}: {detail}")
    failures = sum(1 for status, _, _ in rows if status == FAIL)
    if failures:
        print(f"\n存在 {failures} 项失败，请先修复后再采集。")
        return 1
    print("\n检查通过（Cookie 是否有效只能在真实请求时确认）。")
    return 0


def _server_state_sync(config: Config, logger) -> tuple[str, str, str]:
    status, detail = asyncio.run(_server_state(config, logger))
    return status, "上游服务", detail
