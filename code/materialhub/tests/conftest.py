"""共享测试夹具：临时配置、假 HTTP、 本地文件服务、假适配器。"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from materialhub.adapters.base import AdapterContext, BaseAdapter
from materialhub.config import Settings
from materialhub.models import Availability, Material, SearchQuery
from materialhub.runtime import Runtime

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    home = tmp_path / "home"
    s = Settings.from_env(env={"MATERIALHUB_HOME": str(home)}, home=home)
    # 测试不等待限速/退避
    s.rate_limits = {name: 10_000 for name in s.rate_limits}
    s.timeout = 5
    return s


@pytest.fixture
def runtime(settings: Settings):
    rt = Runtime.create(settings)
    yield rt
    rt.close()


class FakeHttp:
    """按 URL 子串路由的假 HttpClient。"""

    def __init__(self, routes: dict[str, Any]) -> None:
        self.routes = {key: (value if isinstance(value, list) else [value]) for key, value in routes.items()}
        self.calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def _respond(self, method: str, url: str, kwargs: dict[str, Any]) -> Any:
        self.calls.append((method, url, kwargs.get("params")))
        for key, sequence in self.routes.items():
            if key in url:
                response = sequence.pop(0) if len(sequence) > 1 else sequence[0]
                if isinstance(response, Exception):
                    raise response
                return response
        raise AssertionError(f"FakeHttp 未配置 {method} {url}")

    def get_json(self, url: str, **kwargs: Any) -> Any:
        return self._respond("GET", url, kwargs)

    def post_json(self, url: str, **kwargs: Any) -> Any:
        return self._respond("POST", url, kwargs)

    def download(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover - 下载走真实服务
        raise AssertionError("FakeHttp 不提供下载")


def install_fake_http(adapter: BaseAdapter, routes: dict[str, Any]) -> FakeHttp:
    fake = FakeHttp(routes)
    adapter.ctx._clients[adapter.name] = fake  # noqa: SLF001
    return fake


def fixture_json(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class MockAdapter(BaseAdapter):
    """可编程适配器：返回固定素材/抛指定异常，用于管线与工具测试。"""

    name = "mock"
    display_name = "Mock"
    media_types = ("video", "image", "audio")
    preferred_languages = ("zh", "en")

    def __init__(
        self,
        ctx: AdapterContext,
        *,
        available: bool = True,
        reason: str = "就绪",
        results: list[Material] | None = None,
        error: Exception | None = None,
        fetch_error: Exception | None = None,
        repeat: bool = False,
    ) -> None:
        super().__init__(ctx)
        self._available = available
        self._reason = reason
        self.results = results or []
        self.error = error
        self.fetch_error = fetch_error
        self.repeat = repeat
        self.queries: list[str] = []

    def availability(self) -> Availability:
        return Availability(available=self._available, reason=self._reason)

    def search(self, query: SearchQuery) -> list[Material]:
        first_call = not self.queries
        self.queries.append(query.text)
        if self.error is not None:
            raise self.error
        if not first_call and not self.repeat:
            return []
        return [Material.from_dict(m.to_dict()) for m in self.results]

    def fetch(self, material: Material, dest_dir, *, quality="best", prefer_format=None):
        if self.fetch_error is not None:
            raise self.fetch_error
        return super().fetch(material, dest_dir, quality=quality, prefer_format=prefer_format)


def make_mock(name: str, *, ctx: AdapterContext, results: list[Material] | None = None, **kwargs: Any) -> MockAdapter:
    adapter = MockAdapter(ctx, results=results, **kwargs)
    adapter.name = name
    adapter.display_name = name
    return adapter


def wire(runtime: Runtime, *adapters: BaseAdapter) -> dict[str, BaseAdapter]:
    mapping = {adapter.name: adapter for adapter in adapters}
    runtime._adapters = mapping  # noqa: SLF001
    runtime.adapters = lambda names=None, _m=mapping: {  # type: ignore[assignment]
        k: v for k, v in _m.items() if not names or k in names
    }
    return mapping


class _FileHandler(BaseHTTPRequestHandler):
    directory: Path
    counters: dict[str, int] = {}

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?")[0]
        self.counters[path] = self.counters.get(path, 0) + 1
        if path.startswith("/files/"):
            target = self.directory / path.removeprefix("/files/")
            if target.is_file():
                data = target.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
        if path == "/flaky":
            if self.counters[path] < 3:
                self.send_response(503)
                self.send_header("Retry-After", "0")
                self.end_headers()
                return
            data = b"flaky-ok"
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, *args: Any) -> None:
        return


@dataclass
class FileServer:
    base_url: str
    directory: Path
    counters: dict[str, int]
    server: ThreadingHTTPServer

    def url(self, name: str) -> str:
        return f"{self.base_url}/files/{name}"


@pytest.fixture
def file_server(tmp_path: Path):
    directory = tmp_path / "files"
    directory.mkdir()
    (directory / "a.mp4").write_bytes(b"FAKE-VIDEO-A" * 128)
    (directory / "b.mp4").write_bytes(b"FAKE-VIDEO-B" * 128)
    counters: dict[str, int] = {}
    handler = type("Handler", (_FileHandler,), {"directory": directory, "counters": counters})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    fs = FileServer(
        base_url=f"http://127.0.0.1:{server.server_address[1]}",
        directory=directory,
        counters=counters,
        server=server,
    )
    yield fs
    server.shutdown()
    server.server_close()


@pytest.fixture
def adapter_context(settings: Settings) -> AdapterContext:
    return AdapterContext(settings)
