"""假的 DouK-Downloader FastAPI 服务，用于验证抖音适配器的 HTTP 封装。

只模拟接口契约（/douyin/search/general、/detail、/comment、/share、/account），
不涉及真实抖音数据，也不包含任何绕过风控的逻辑。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse


def create_app(media_dir: str | Path, *, cookie: str = "test-cookie") -> FastAPI:
    media_path = Path(media_dir)
    app = FastAPI()
    app.state.data = {
        "search_calls": 0,
        "detail_calls": 0,
        "comment_calls": 0,
        "share_calls": 0,
        "account_calls": 0,
        "fail_times": 0,
        "expected_cookie": cookie,
        "reject_cookie": False,
    }

    def _base(request: Request) -> str:
        return str(request.base_url).rstrip("/")

    def _video_item(request: Request, *, media_name: str = "a.mp4") -> dict[str, Any]:
        base = _base(request)
        return {
            "aweme_id": "7300000000000000001",
            "desc": "城市夜景 航拍 #城市 #夜景",
            "create_time": 1690000000,
            "author": {"nickname": "测试作者", "uid": "user-1", "sec_uid": "sec-1"},
            "statistics": {"digg_count": 100, "comment_count": 5, "share_count": 2},
            "text_extra": [{"hashtag_name": "城市"}, {"hashtag_name": "夜景"}],
            "video": {
                "duration": 12000,
                "width": 1920,
                "height": 1080,
                "cover": {"url_list": [f"{base}/media/cover.jpg"]},
                "play_addr": {
                    "url_list": [f"{base}/media/{media_name}"],
                    "width": 1920,
                    "height": 1080,
                    "data_size": 4096,
                },
                "bit_rate": [
                    {
                        "gear_name": "1080p",
                        "data_size": 4096,
                        "play_addr": {
                            "url_list": [f"{base}/media/{media_name}"],
                            "width": 1920,
                            "height": 1080,
                        },
                    }
                ],
            },
        }

    def _image_item(request: Request) -> dict[str, Any]:
        base = _base(request)
        return {
            "aweme_id": "7300000000000000002",
            "desc": "城市夜景 图片",
            "create_time": 1690000100,
            "author": {"nickname": "测试作者", "uid": "user-1"},
            "images": [
                {"url_list": [f"{base}/media/image.jpg"]},
                {"url_list": [f"{base}/media/image2.jpg"]},
            ],
            "text_extra": [{"hashtag_name": "夜景"}],
        }

    def _check_cookie(request: Request) -> JSONResponse | None:
        header = request.headers.get("cookie", "")
        if app.state.data["reject_cookie"] or app.state.data["expected_cookie"] not in header:
            return JSONResponse({"code": 401, "message": "cookie 无效或已过期"}, status_code=200)
        return None

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/media/{name}")
    async def media_file(name: str) -> Any:
        target = media_path / name
        if not target.is_file():
            return JSONResponse({"code": 404, "message": "not found"}, status_code=404)
        return FileResponse(target)

    @app.post("/douyin/search/general")
    async def search(request: Request) -> Any:
        await request.json()
        data = app.state.data
        data["search_calls"] += 1
        if data["fail_times"] > 0:
            data["fail_times"] -= 1
            return JSONResponse({"code": 500, "message": "upstream error"}, status_code=500)
        invalid = _check_cookie(request)
        if invalid is not None:
            return invalid
        return {
            "code": 0,
            "message": "ok",
            "data": [
                {"type": 1, "aweme_info": _video_item(request)},
                {"type": 1, "aweme_info": _image_item(request)},
            ],
        }

    @app.post("/douyin/detail")
    async def detail(request: Request) -> Any:
        body = await request.json()
        app.state.data["detail_calls"] += 1
        if not body.get("aweme_id"):
            return {"code": 400, "message": "aweme_id 不能为空"}
        invalid = _check_cookie(request)
        if invalid is not None:
            return invalid
        return {"code": 0, "message": "ok", "data": _video_item(request, media_name="b.mp4")}

    @app.post("/douyin/comment")
    async def comment(request: Request) -> Any:
        await request.json()
        app.state.data["comment_calls"] += 1
        return {"code": 0, "data": [{"text": "好看", "digg_count": 1}]}

    @app.post("/douyin/share")
    async def share(request: Request) -> Any:
        body = await request.json()
        app.state.data["share_calls"] += 1
        return {"code": 0, "data": {"share_url": body.get("share_url"), "aweme_id": "7300000000000000001"}}

    @app.post("/douyin/account")
    async def account(request: Request) -> Any:
        body = await request.json()
        app.state.data["account_calls"] += 1
        return {"code": 0, "data": {"sec_user_id": body.get("sec_user_id"), "nickname": "测试作者"}}

    return app
