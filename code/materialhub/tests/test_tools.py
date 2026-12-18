"""Agent 工具接口测试。"""

from __future__ import annotations

from pathlib import Path

from materialhub.license import license_from_cc
from materialhub.models import Material
from materialhub.tools import TOOL_SPECS, Toolbox, call_tool, list_tools

from conftest import make_mock, wire


def _material(source: str, sid: str, *, page: str, download: str | None = None, **kwargs) -> Material:
    return Material(
        source=source,
        source_id=sid,
        media_type=kwargs.pop("media_type", "video"),
        title=kwargs.pop("title", f"素材 {sid}"),
        page_url=page,
        download_url=download,
        **kwargs,
    )


def _toolbox(runtime, file_server) -> Toolbox:
    adapter = make_mock(
        "mock_src",
        ctx=runtime.ctx,
        results=[
            _material(
                "mock_src",
                "1",
                page="https://example.com/m/1",
                download=file_server.url("a.mp4"),
                author="作者A",
                duration=12.5,
                width=1920,
                height=1080,
                tags=["城市", "夜景"],
                license=license_from_cc("CC BY 4.0"),
            ),
            _material("mock_src", "2", page="https://example.com/m/2"),
        ],
    )
    wire(runtime, adapter)
    return Toolbox(runtime)


def test_tool_specs_cover_required_interfaces():
    assert {"search_materials", "fetch_material", "list_materials", "check_license"} <= set(TOOL_SPECS)
    tools = list_tools()
    assert all({"name", "description", "input", "output"} <= set(tool) for tool in tools)


def test_search_materials_tool(runtime, file_server):
    toolbox = _toolbox(runtime, file_server)
    result = toolbox.search_materials(
        {"request": "城市夜景 航拍", "sources": ["mock_src"], "media_types": ["video"], "limit_per_source": 5}
    )
    assert result["ok"] is True
    assert result["counts"]["found"] == 2
    assert result["counts"]["new"] == 2
    assert result["queries"]
    assert len(result["materials"]) == 2
    first = result["materials"][0]
    assert first["material_id"].startswith("mock_src:")
    assert first["license"] == "CC BY 4.0"
    assert first["resolution"] == "1920x1080"
    assert first["status"] == "new"


def test_search_materials_validates_request(runtime):
    toolbox = Toolbox(runtime)
    result = toolbox.search_materials({"request": "  "})
    assert result["ok"] is False
    assert result["error_code"] == "invalid_argument"


def test_fetch_material_tool(runtime, file_server):
    toolbox = _toolbox(runtime, file_server)
    toolbox.search_materials({"request": "城市夜景", "sources": ["mock_src"], "limit_per_source": 2})
    result = toolbox.fetch_material({"material_id": "mock_src:1", "quality": "720"})
    assert result["ok"] is True
    assert Path(result["path"]).exists()
    assert len(result["sha256"]) == 64
    assert result["license"]["name"] == "CC BY 4.0"
    assert result["status"] == "downloaded"


def test_fetch_material_unknown_id(runtime):
    result = Toolbox(runtime).fetch_material({"material_id": "nope:1"})
    assert result["ok"] is False
    assert result["error_code"] == "unknown_material"


def test_list_materials_tool(runtime, file_server):
    toolbox = _toolbox(runtime, file_server)
    toolbox.search_materials({"request": "城市夜景", "sources": ["mock_src"]})
    result = toolbox.list_materials({"source": "mock_src", "limit": 10})
    assert result["ok"] is True
    assert result["count"] == 2
    filtered = toolbox.list_materials({"media_type": "image"})
    assert filtered["count"] == 0


def test_check_license_tool(runtime, file_server):
    toolbox = _toolbox(runtime, file_server)
    toolbox.search_materials({"request": "城市夜景", "sources": ["mock_src"]})
    result = toolbox.check_license({"material_id": "mock_src:1"})
    assert result["ok"] is True
    assert result["assessment"]["allowed"] is True
    assert result["assessment"]["required_actions"]

    parsed = toolbox.check_license({"license_text": "CC BY-NC 4.0", "intended_use": "commercial"})
    assert parsed["ok"] is True
    assert parsed["assessment"]["allowed"] is False

    by_url = toolbox.check_license({"license_url": "https://creativecommons.org/publicdomain/zero/1.0/"})
    assert by_url["license"]["commercial_use"] is True


def test_get_material_and_failures(runtime, file_server):
    toolbox = _toolbox(runtime, file_server)
    toolbox.search_materials({"request": "城市夜景", "sources": ["mock_src"]})
    material = toolbox.get_material({"material_id": "mock_src:1"})
    assert material["ok"] is True
    assert material["material"]["uid"] == "mock_src:1"
    assert toolbox.get_material({"material_id": "x:1"})["ok"] is False

    runtime.store.record_failure(source="mock_src", stage="search", error="boom")
    failures = toolbox.list_failures({"source": "mock_src"})
    assert failures["count"] == 1
    assert failures["failures"][0]["error"] == "boom"


def test_plan_queries_tool(runtime):
    result = Toolbox(runtime).plan_queries({"request": "城市夜景航拍", "media_types": ["video"]})
    assert result["ok"] is True
    assert result["queries"]
    assert all("text" in item for item in result["queries"])


def test_list_sources_tool(runtime):
    result = Toolbox(runtime).list_sources({})
    assert result["ok"] is True
    names = {item["name"] for item in result["sources"]}
    assert {"douyin", "bilibili", "youtube", "pexels", "pixabay", "internet_archive", "wikimedia"} <= names
    pexels = next(item for item in result["sources"] if item["name"] == "pexels")
    assert pexels["available"] is False


def test_call_tool_helpers(runtime, file_server):
    toolbox = _toolbox(runtime, file_server)
    result = call_tool("search_materials", {"request": "城市夜景", "sources": ["mock_src"]}, toolbox=toolbox)
    assert result["ok"] is True
    unknown = call_tool("nope", {}, toolbox=toolbox)
    assert unknown["ok"] is False and unknown["error_code"] == "unknown_tool"
    direct = call_tool("plan_queries", {"request": "城市夜景"}, runtime=runtime)
    assert direct["ok"] is True
