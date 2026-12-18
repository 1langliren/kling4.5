"""离线 mock 上游：按 DouK-Downloader Web API 的响应结构回放 fixtures。

仅用于本地验证采集流程（解析、限速、重试、输出），不访问抖音。
启动后可用 `--server-url` 把它当作上游：

    python -m douyin_collector.mock_upstream --port 5599
    douyin-collect search --keyword "AI 视频" --server-url http://127.0.0.1:5599
"""

from __future__ import annotations

import argparse
import copy
import json
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
MEDIA_URL = "__MOCK_MEDIA__"
MEDIA_BYTES = b"\x00\x00\x00\x20ftypisom-fake-mp4-for-offline-test"


def load_fixtures() -> dict:
    result = {}
    for name in ("search_general", "account", "detail", "comments"):
        result[name] = json.loads((FIXTURE_DIR / f"{name}.json").read_text(encoding="utf-8"))
    return result


class MockState:
    def __init__(self, latency: float = 0.0):
        self.latency = max(0.0, latency)
        self.counters: Counter[str] = Counter()


class MockHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "MockDouK/1.0"

    def log_message(self, format, *args):  # noqa: A002 - 关闭默认访问日志
        return

    @property
    def state(self) -> MockState:
        return self.server.state  # type: ignore[attr-defined]

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _data(self, data) -> None:
        self._json(
            200,
            {
                "message": "获取数据成功！" if data is not None else "获取数据失败！",
                "data": data,
                "params": {},
                "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            },
        )

    def _base_url(self) -> str:
        host, port = self.server.server_address[:2]
        return f"http://{host}:{port}"

    def _with_media(self, value):
        if isinstance(value, dict):
            return {key: self._with_media(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._with_media(item) for item in value]
        if value == MEDIA_URL:
            return f"{self._base_url()}/media/sample.mp4"
        return value

    def do_GET(self) -> None:  # noqa: N802
        if self.path.rstrip("/") == "/token":
            self._json(200, {"message": "验证成功！", "data": None, "params": None, "time": "now"})
            return
        if self.path.startswith("/media/"):
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(len(MEDIA_BYTES)))
            self.end_headers()
            self.wfile.write(MEDIA_BYTES)
            return
        self._json(404, {"message": "Not Found", "data": None})

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json(400, {"message": "请求体不是合法 JSON", "data": None})
            return

        if self.state.latency:
            time.sleep(self.state.latency)

        fixtures = self.server.fixtures  # type: ignore[attr-defined]
        path = self.path.split("?", 1)[0].rstrip("/")

        if path in ("/douyin/search/general", "/douyin/search/video"):
            keyword = str(payload.get("keyword") or "")
            if keyword == "__business_error__":
                self._json(
                    200,
                    {
                        "message": "请先登录，再继续搜索吧（mock 业务失败）",
                        "data": None,
                        "params": payload,
                        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                    },
                )
                return
            if keyword == "__retry__":
                self.state.counters["retry"] += 1
                if self.state.counters["retry"] <= 2:
                    self._json(429, {"message": "Too Many Requests（mock 限流）", "data": None})
                    return
            items = copy.deepcopy(fixtures["search_general"])
            if path.endswith("/video"):
                items = [item for item in items if "视频" in str(item.get("type") or "")]
            self._data(self._with_media(items))
            return

        if path == "/douyin/account":
            self._data(self._with_media(copy.deepcopy(fixtures["account"])))
            return

        if path == "/douyin/detail":
            self._data(self._with_media(copy.deepcopy(fixtures["detail"])))
            return

        if path == "/douyin/comment":
            count = int(payload.get("count") or 20)
            self._data(self._with_media(copy.deepcopy(fixtures["comments"])[:count]))
            return

        if path == "/douyin/share":
            self._json(
                200,
                {
                    "message": "请求链接成功！",
                    "url": f"{self._base_url()}/video/7300000000000000001",
                    "params": payload,
                    "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                },
            )
            return

        self._json(404, {"message": f"未实现的接口: {path}", "data": None})


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    *,
    latency: float = 0.0,
) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), MockHandler)
    server.daemon_threads = True
    server.state = MockState(latency)  # type: ignore[attr-defined]
    server.fixtures = load_fixtures()  # type: ignore[attr-defined]
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="离线 mock 上游服务（DouK-Downloader Web API 结构）")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5599)
    parser.add_argument("--latency", type=float, default=0.0, help="每次请求的附加延时（秒）")
    args = parser.parse_args()
    server = create_server(args.host, args.port, latency=args.latency)
    host, port = server.server_address[:2]
    print(f"Mock 上游已启动: http://{host}:{port}", flush=True)
    print(f'示例: douyin-collect search --keyword "AI 视频" --server-url http://{host}:{port} --out data-mock', flush=True)
    print("按 Ctrl+C 停止", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
