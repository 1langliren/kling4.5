"""离线端到端测试：mock 上游 + CLI 子进程。"""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from douyin_collector.mock_upstream import create_server

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SECRET = "SUPERSECRETCOOKIEVALUE"


@pytest.fixture()
def mock_server():
    server = create_server("127.0.0.1", 0, latency=0.0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    yield f"http://{host}:{port}"
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


def _run_cli(tmp_path: Path, server_url: str, *args: str, env_extra: dict | None = None):
    env = os.environ.copy()
    env.update(
        {
            "PYTHONPATH": str(SRC),
            "DOUYIN_MIN_INTERVAL": "0",
            "DOUYIN_MAX_INTERVAL": "0",
            "DOUYIN_MAX_RETRIES": "3",
            "DOUYIN_COOKIE": SECRET,
            "DOUYIN_OUT_DIR": str(tmp_path),
        }
    )
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", "douyin_collector", *args, "--server-url", server_url, "--out", str(tmp_path)],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
        timeout=180,
    )


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_search_writes_jsonl_csv_and_skips_on_rerun(tmp_path, mock_server):
    result = _run_cli(tmp_path, mock_server, "search", "--keyword", "AI 视频")
    assert result.returncode == 0, result.stderr
    assert "新写入作品: 5" in result.stdout

    works = _read_jsonl(tmp_path / "works.jsonl")
    assert len(works) == 5
    by_id = {item["work_id"]: item for item in works}
    assert by_id["7300000000000000002"]["comment_count"] is None
    assert by_id["7300000000000000004"]["digg_count"] is None
    assert by_id["7300000000000000001"]["digg_count"] == 12800

    with (tmp_path / "works.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 5
    row2 = next(item for item in rows if item["work_id"] == "7300000000000000002")
    assert row2["comment_count"] == ""

    rerun = _run_cli(tmp_path, mock_server, "search", "--keyword", "AI 视频")
    assert rerun.returncode == 0, rerun.stderr
    assert len(_read_jsonl(tmp_path / "works.jsonl")) == 5
    assert "重复跳过" in rerun.stdout


def test_comments_command_and_with_comments(tmp_path, mock_server):
    result = _run_cli(tmp_path, mock_server, "video", "--id", "7300000000000000001", "--with-comments")
    assert result.returncode == 0, result.stderr
    assert "新写入作品: 1" in result.stdout
    comments = _read_jsonl(tmp_path / "comments.jsonl")
    assert len(comments) == 6
    assert comments[0]["work_id"] == "7300000000000000001"
    assert comments[0]["text"]

    other = tmp_path / "second"
    result = _run_cli(other, mock_server, "comments", "--id", "7300000000000000001")
    assert result.returncode == 0, result.stderr
    assert len(_read_jsonl(other / "comments.jsonl")) == 6


def test_retry_on_429(tmp_path, mock_server):
    result = _run_cli(tmp_path, mock_server, "search", "--keyword", "__retry__")
    assert result.returncode == 0, result.stderr
    assert "新写入作品: 5" in result.stdout
    log = next((tmp_path / "logs").glob("*.log")).read_text(encoding="utf-8")
    assert "可重试状态码 429" in log


def test_business_error_exit_code(tmp_path, mock_server):
    result = _run_cli(tmp_path, mock_server, "search", "--keyword", "__business_error__")
    assert result.returncode == 2
    assert "未返回可用数据" in result.stderr


def test_download_media(tmp_path, mock_server):
    result = _run_cli(tmp_path, mock_server, "search", "--keyword", "AI 视频", "--download", "--max-items", "2")
    assert result.returncode == 0, result.stderr
    works = _read_jsonl(tmp_path / "works.jsonl")
    first = works[0]
    assert first["download_status"] == "downloaded"
    assert (tmp_path / first["video_path"]).is_file()
    assert (tmp_path / first["video_path"]).stat().st_size > 0


def test_cookie_never_written(tmp_path, mock_server):
    result = _run_cli(tmp_path, mock_server, "search", "--keyword", "AI 视频")
    assert result.returncode == 0, result.stderr
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert SECRET not in path.read_text(encoding="utf-8", errors="ignore"), path
    assert SECRET not in result.stdout
    assert SECRET not in result.stderr


def test_missing_upstream_is_reported(tmp_path):
    env = os.environ.copy()
    env.update({"PYTHONPATH": str(SRC), "DOUYIN_OUT_DIR": str(tmp_path), "DOUYIN_MIN_INTERVAL": "0"})
    result = subprocess.run(
        [sys.executable, "-m", "douyin_collector", "search", "--keyword", "x", "--server-url", "http://127.0.0.1:9"],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
        timeout=60,
    )
    assert result.returncode == 4
    assert "上游不可用" in result.stderr
