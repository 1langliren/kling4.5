from __future__ import annotations

import json
import os
from pathlib import Path

from materialhub.cli import build_parser, main
from materialhub.config import Settings
from materialhub.license import license_from_cc
from materialhub.models import Material
from materialhub.runtime import Runtime

from conftest import make_mock, wire


def _seed(home: Path) -> None:
    settings = Settings.from_env(env={"MATERIALHUB_HOME": str(home)}, home=home)
    runtime = Runtime.create(settings)
    try:
        runtime.store.upsert_material(
            Material(
                source="bilibili",
                source_id="BV1cL411V7Nf",
                media_type="video",
                title="城市夜景 4K 素材",
                page_url="https://www.bilibili.com/video/BV1cL411V7Nf",
                author="测试UP",
                duration=214,
                license=license_from_cc("CC BY-NC 4.0"),
            )
        )
        runtime.store.record_failure(source="bilibili", stage="search", target="关键词", error="412 风控")
    finally:
        runtime.close()


def _out(capsys) -> str:
    return capsys.readouterr().out


def test_cli_init_and_config(tmp_path, capsys):
    home = tmp_path / "home"
    assert main(["--home", str(home), "--json", "init"]) == 0
    payload = json.loads(_out(capsys))
    assert Path(payload["db_path"]).parent.exists()
    assert Path(payload["library_dir"]).exists()

    assert main(["--home", str(home), "--json", "config"]) == 0
    summary = json.loads(_out(capsys))
    assert summary["home"] == str(home.resolve())


def test_cli_plan_json(tmp_path, capsys):
    assert main(["--home", str(tmp_path / "h"), "--json", "plan", "城市夜景航拍", "--media", "video"]) == 0
    payload = json.loads(_out(capsys))
    assert payload["ok"] is True
    assert payload["queries"]
    assert any(q["language"] == "en" for q in payload["queries"])


def test_cli_sources_json(tmp_path, capsys):
    assert main(["--home", str(tmp_path / "h"), "--json", "sources"]) == 0
    payload = json.loads(_out(capsys))
    names = {item["name"] for item in payload["sources"]}
    assert "douyin" in names and "bilibili" in names
    assert all("available" in item for item in payload["sources"])


def test_cli_sources_human_output(tmp_path, capsys):
    assert main(["--home", str(tmp_path / "h"), "sources"]) == 0
    output = _out(capsys)
    assert "来源" in output
    assert "bilibili" in output


def test_cli_list_show_and_license(tmp_path, capsys):
    home = tmp_path / "h"
    _seed(home)
    assert main(["--home", str(home), "--json", "list", "--source", "bilibili"]) == 0
    listing = json.loads(_out(capsys))
    assert listing["count"] == 1
    assert listing["items"][0]["uid"] == "bilibili:BV1cL411V7Nf"

    assert main(["--home", str(home), "--json", "show", "bilibili:BV1cL411V7Nf"]) == 0
    shown = json.loads(_out(capsys))
    assert shown["material"]["author"] == "测试UP"

    assert main(["--home", str(home), "--json", "license", "bilibili:BV1cL411V7Nf"]) == 0
    licensed = json.loads(_out(capsys))
    assert licensed["assessment"]["allowed"] is False
    assert licensed["license"]["name"].startswith("CC BY-NC")

    assert main(["--home", str(home), "--json", "license", "unknown:1"]) == 1


def test_cli_list_human_output(tmp_path, capsys):
    home = tmp_path / "h"
    _seed(home)
    assert main(["--home", str(home), "list"]) == 0
    output = _out(capsys)
    assert "城市夜景" in output
    assert "bilibili" in output


def test_cli_failures_and_export(tmp_path, capsys):
    home = tmp_path / "h"
    _seed(home)
    assert main(["--home", str(home), "--json", "failures"]) == 0
    failures = json.loads(_out(capsys))
    assert failures["failures"][0]["source"] == "bilibili"

    out_file = tmp_path / "export.jsonl"
    assert main(["--home", str(home), "export", "--out", str(out_file)]) == 0
    assert out_file.exists()
    lines = out_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["uid"] == "bilibili:BV1cL411V7Nf"


def test_cli_stats_and_tool_list(tmp_path, capsys):
    home = tmp_path / "h"
    _seed(home)
    assert main(["--home", str(home), "--json", "stats"]) == 0
    stats = json.loads(_out(capsys))
    assert stats["materials"] == 1

    assert main(["--home", str(home), "--json", "tool", "--list"]) == 0
    tools = json.loads(_out(capsys))
    assert "search_materials" in tools["tools"]


def test_cli_tool_list_sources(tmp_path, capsys):
    assert main(["--home", str(tmp_path / "h"), "--json", "tool", "list_sources"]) == 0
    payload = json.loads(_out(capsys))
    assert payload["ok"] is True
    assert payload["sources"]


def test_cli_run_with_mock_adapter(runtime, file_server, tmp_path, capsys, monkeypatch):
    material = Material(
        source="mock_cli",
        source_id="1",
        media_type="video",
        title="城市夜景",
        page_url="https://example.com/cli/1",
        download_url=file_server.url("a.mp4"),
    )
    wire(runtime, make_mock("mock_cli", ctx=runtime.ctx, results=[material]))
    runtime.close = lambda: None  # type: ignore[method-assign]
    monkeypatch.setattr(
        Runtime, "create", classmethod(lambda cls, settings=None, **kwargs: runtime)
    )
    code = main(
        [
            "--home", str(runtime.settings.home), "--json", "run", "城市夜景",
            "--sources", "mock_cli", "--media", "video", "--limit", "2", "--max-downloads", "1",
        ]
    )
    assert code == 0
    payload = json.loads(_out(capsys))
    assert payload["ok"] is True
    assert payload["counts"]["downloaded"] == 1
    assert payload["downloads"][0]["status"] == "downloaded"
    assert Path(payload["downloads"][0]["path"]).exists()


def test_cli_run_human_output(runtime, file_server, tmp_path, capsys, monkeypatch):
    material = Material(
        source="mock_cli2",
        source_id="1",
        media_type="video",
        title="城市夜景",
        page_url="https://example.com/cli/2",
        download_url=file_server.url("b.mp4"),
    )
    wire(runtime, make_mock("mock_cli2", ctx=runtime.ctx, results=[material]))
    runtime.close = lambda: None  # type: ignore[method-assign]
    monkeypatch.setattr(
        Runtime, "create", classmethod(lambda cls, settings=None, **kwargs: runtime)
    )
    code = main(
        ["--home", str(runtime.settings.home), "run", "城市夜景", "--sources", "mock_cli2"]
    )
    assert code == 0
    output = _out(capsys)
    assert "已下载" in output
    assert "城市夜景" in output


def test_cli_parser_accepts_flags_after_subcommand():
    parser = build_parser()
    args = parser.parse_args(["search", "--json", "--sources", "bilibili", "城市夜景"])
    assert args.json is True
    assert args.sources == "bilibili"
    assert args.request == "城市夜景"
