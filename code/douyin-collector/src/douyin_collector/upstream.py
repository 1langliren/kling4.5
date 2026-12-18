"""上游服务生命周期：自动拉起 / 外部已有服务。"""

from __future__ import annotations

import asyncio
import logging
import os
import socket
import subprocess
import sys
import tomllib
from collections import deque
from pathlib import Path

import httpx

from .config import Config
from .errors import ConfigError, UpstreamUnavailable

BOOT_MODULE = "douyin_collector.upstream_boot"
REQUIRED_FILES = ("main.py", "src/application/main_server.py")


class UpstreamServer:
    def __init__(self, config: Config, logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.process: asyncio.subprocess.Process | None = None
        self._tail: deque[str] = deque(maxlen=30)
        self._pump_task: asyncio.Task | None = None

    # ---------- 环境检查 ----------
    def home(self) -> Path:
        home = self.config.upstream.home.strip()
        if not home:
            raise ConfigError(
                "未配置上游目录：请设置 upstream.home、DOUYIN_UPSTREAM_HOME，"
                "或使用 --server-url 连接已启动的上游服务"
            )
        path = Path(home).expanduser().resolve()
        if not path.is_dir():
            raise ConfigError(f"上游目录不存在: {path}")
        missing = [name for name in REQUIRED_FILES if not (path / name).is_file()]
        if missing:
            raise ConfigError(f"上游目录缺少文件: {', '.join(missing)}；请确认是 DouK-Downloader 5.x 仓库")
        return path

    def python_executable(self, home: Path) -> str:
        configured = self.config.upstream.python.strip()
        if configured:
            return configured
        candidates = [
            home / ".venv" / "bin" / "python",
            home / "venv" / "bin" / "python",
            home / ".venv" / "Scripts" / "python.exe",
        ]
        for candidate in candidates:
            if candidate.is_file():
                return str(candidate)
        return sys.executable

    @staticmethod
    def upstream_version(home: Path) -> str:
        path = home / "pyproject.toml"
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
            return str(data.get("project", {}).get("version", "unknown"))
        except (OSError, tomllib.TOMLDecodeError):
            return "unknown"

    @staticmethod
    def check_dependencies(python: str) -> tuple[bool, str]:
        try:
            completed = subprocess.run(
                [python, "-c", "import fastapi, uvicorn, curl_cffi, aiosqlite, pydantic, rich"],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return False, str(exc)
        if completed.returncode == 0:
            return True, ""
        output = (completed.stderr or completed.stdout or "").strip()
        return False, output.splitlines()[-1] if output else "未知错误"

    # ---------- 生命周期 ----------
    async def __aenter__(self) -> UpstreamServer:
        if self.config.external_server:
            await self._check_external()
            return self
        await self._start_managed()
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self.stop()

    async def _check_external(self) -> None:
        url = self.config.server_url
        async with httpx.AsyncClient(timeout=5) as client:
            try:
                response = await client.get(f"{url}/token")
            except httpx.HTTPError as exc:
                raise UpstreamUnavailable(
                    f"无法连接外部上游服务 {url}（{exc}）。请先按 README 启动 DouK-Downloader 的 Web API 模式"
                ) from exc
        if response.status_code != 200:
            raise UpstreamUnavailable(f"外部上游服务 {url}/token 返回 HTTP {response.status_code}")
        self.logger.info("使用外部上游服务: %s", url)

    async def _start_managed(self) -> None:
        home = self.home()
        python = self.python_executable(home)
        host = self.config.upstream.host
        port = self.config.upstream.port
        if _port_in_use(host, port):
            raise UpstreamUnavailable(
                f"端口 {host}:{port} 已被占用。如已有上游服务在运行，请改用 --server-url 连接，或修改 upstream.port"
            )
        env = os.environ.copy()
        package_src = str(Path(__file__).resolve().parent.parent)
        env["PYTHONPATH"] = os.pathsep.join(
            [package_src, str(home)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])
        )
        env["PYTHONUNBUFFERED"] = "1"
        env["DOUK_MAX_RETRY"] = str(self.config.request.max_retries)
        env["DOUK_TIMEOUT"] = str(int(self.config.request.timeout))
        cookie = self.config.cookie()
        if cookie:
            env["DOUYIN_COOKIE"] = cookie

        self.logger.info("启动上游服务: %s（%s）", python, home)
        self.logger.debug("上游版本: %s", self.upstream_version(home))
        self.process = await asyncio.create_subprocess_exec(
            python,
            "-m",
            BOOT_MODULE,
            "--host",
            host,
            "--port",
            str(port),
            cwd=str(home),
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        self._pump_task = asyncio.create_task(self._pump_output())
        try:
            await self._wait_ready(host, port)
        except BaseException:
            await self.stop()
            raise
        self.logger.info("上游服务已就绪: %s", self.config.server_url)

    async def _pump_output(self) -> None:
        assert self.process is not None and self.process.stdout is not None
        while True:
            line = await self.process.stdout.readline()
            if not line:
                break
            text = line.decode("utf-8", errors="replace").rstrip()
            if text:
                self._tail.append(text)
                self.logger.debug("upstream | %s", text)

    async def _wait_ready(self, host: str, port: int) -> None:
        assert self.process is not None
        deadline = asyncio.get_running_loop().time() + self.config.upstream.startup_timeout
        url = f"http://{host}:{port}/token"
        async with httpx.AsyncClient(timeout=3) as client:
            while asyncio.get_running_loop().time() < deadline:
                if self.process.returncode is not None:
                    tail = "\n".join(self._tail) or "（无输出）"
                    raise UpstreamUnavailable(f"上游进程提前退出（code={self.process.returncode}）：\n{tail}")
                try:
                    response = await client.get(url)
                except httpx.HTTPError:
                    await asyncio.sleep(0.5)
                    continue
                if response.status_code == 200:
                    return
                await asyncio.sleep(0.5)
        tail = "\n".join(self._tail) or "（无输出）"
        raise UpstreamUnavailable(
            f"上游服务在 {self.config.upstream.startup_timeout:.0f}s 内未就绪：\n{tail}"
        )

    async def stop(self) -> None:
        process = self.process
        self.process = None
        if process is not None and process.returncode is None:
            self.logger.info("停止上游服务（pid=%s）", process.pid)
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=10)
            except TimeoutError:
                process.kill()
                await process.wait()
        if self._pump_task is not None:
            self._pump_task.cancel()
            try:
                await self._pump_task
            except asyncio.CancelledError:
                pass
            except Exception:  # noqa: BLE001 - 关闭阶段不再抛出
                pass
            self._pump_task = None


def _port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0
