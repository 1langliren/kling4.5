"""在上游 DouK-Downloader 的 Python 环境中启动其 Web API（无 TUI）。

由 :mod:`douyin_collector.upstream` 以子进程方式调用，需要在 PYTHONPATH 中包含
上游仓库根目录。仅适配 DouK-Downloader 5.x（见 upstream_reference）。
"""

from __future__ import annotations

import argparse
import asyncio
import os


def _abort(message: str) -> None:
    print(f"[upstream_boot] {message}", flush=True)
    raise SystemExit(3)


async def serve(host: str, port: int) -> None:
    try:
        from src.application.main_server import APIServer
        from src.config import Parameter, Settings
        from src.custom import VERSION_MAJOR, VOLUME, __VERSION__
        from src.manager import Database, DownloadRecorder
        from src.module import Cookie
        from src.record import BaseLogger
        from src.tools import ColorfulConsole
    except ImportError as exc:  # 上游结构变化或 PYTHONPATH 缺失
        _abort(f"无法导入上游模块（{exc}）。请确认 upstream.home 指向 DouK-Downloader 5.x 仓库根目录。")

    if VERSION_MAJOR != 5:
        _abort(f"仅适配 DouK-Downloader 5.x，当前版本 {__VERSION__}，请更换仓库版本或调整适配层。")

    console = ColorfulConsole()
    settings = Settings(VOLUME, console)
    values = settings.read()
    # 仅内存覆盖，不写回 settings.json：Cookie 不落盘
    cookie = os.environ.get("DOUYIN_COOKIE", "").strip()
    if cookie:
        values["cookie"] = cookie
    values["download"] = False
    values["storage_format"] = ""  # 由封装层统一输出 JSONL/CSV
    values["folder_mode"] = False
    values["max_retry"] = max(1, int(os.environ.get("DOUK_MAX_RETRY", "3")))
    values["timeout"] = max(5, int(float(os.environ.get("DOUK_TIMEOUT", "30"))))

    database = Database()
    await database.__aenter__()
    parameter = None
    try:
        config = {row["NAME"]: row["VALUE"] for row in await database.read_config_data()}
        recorder = DownloadRecorder(database, config.get("Record", 0), console)
        parameter = Parameter(
            settings,
            Cookie(settings, console),
            logger=BaseLogger,  # 不写上游日志文件，避免请求体被记录
            console=console,
            recorder=recorder,
            **values,
        )
        parameter.set_headers_cookie()
        console.print(f"[upstream_boot] DouK-Downloader {__VERSION__} API 启动 {host}:{port}", highlight=False)
        await APIServer(parameter, database).run_server(host, port, log_level="info")
    finally:
        if parameter is not None:
            await parameter.close_client()
        await database.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="启动 DouK-Downloader Web API（无 TUI）")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5555)
    args = parser.parse_args()
    try:
        asyncio.run(serve(args.host, args.port))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
