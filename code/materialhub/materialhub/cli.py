"""素材中控 CLI。"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Sequence

from .adapters import describe_sources
from .config import Settings
from .license import check_material_license
from .models import Material
from .pipeline import MaterialPipeline, PipelineReport
from .runtime import Runtime
from .tools import TOOL_SPECS, Toolbox, call_tool
from .util import truncate

LOGGER = logging.getLogger("materialhub")


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="输出 JSON")
    common.add_argument("--home", default=argparse.SUPPRESS, help="数据目录（默认 ~/.materialhub）")
    common.add_argument("--config", default=argparse.SUPPRESS, help="TOML 配置文件路径")
    common.add_argument("-v", "--verbose", action="count", default=argparse.SUPPRESS, help="详细日志")

    parser = argparse.ArgumentParser(
        prog="materialhub",
        description="素材中控：需求 → 检索词 → 跨平台检索/下载 → 元数据与许可归档",
        parents=[common],
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", parents=[common], help="初始化数据目录与 SQLite 索引")
    sub.add_parser("config", parents=[common], help="查看当前配置（脱敏）")
    sub.add_parser("sources", parents=[common], help="列出适配器与可用性")
    sub.add_parser("stats", parents=[common], help="素材库统计")

    plan = sub.add_parser("plan", parents=[common], help="需求 → 检索词")
    plan.add_argument("request", help="素材需求描述")
    plan.add_argument("--media", default="video", help="video,image,audio（可逗号分隔）")
    plan.add_argument("--max-specs", type=int, default=8)

    search = sub.add_parser("search", parents=[common], help="跨源检索并入库（不下载）")
    search.add_argument("request")
    _add_search_args(search)
    search.add_argument("--limit", type=int, default=10, help="每来源每检索词条数")
    search.add_argument("--show-queries", action="store_true", help="在人类可读输出中展示检索词")

    run = sub.add_parser("run", parents=[common], help="检索 + 去重 + 下载 + 归档")
    run.add_argument("request")
    _add_search_args(run)
    run.add_argument("--limit", type=int, default=10)
    run.add_argument("--max-downloads", type=int, default=5)
    run.add_argument("--quality", default="best", help="best/smallest/1080/720")
    run.add_argument("--format", dest="prefer_format", help="偏好格式，如 mp4/jpg")
    run.add_argument("--dry-run", action="store_true", help="只检索入库不下载")

    listing = sub.add_parser("list", parents=[common], help="查询本地素材库")
    listing.add_argument("--source")
    listing.add_argument("--media")
    listing.add_argument("--status")
    listing.add_argument("--query", help="标题/标签模糊匹配")
    listing.add_argument("--limit", type=int, default=20)
    listing.add_argument("--offset", type=int, default=0)

    show = sub.add_parser("show", parents=[common], help="查看单条素材完整元数据")
    show.add_argument("material_id")

    lic = sub.add_parser("license", parents=[common], help="查看素材许可与使用限制")
    lic.add_argument("material_id")
    lic.add_argument("--use", dest="intended_use", default="commercial",
                     choices=["commercial", "internal", "editorial", "personal"])

    failures = sub.add_parser("failures", parents=[common], help="查看失败记录")
    failures.add_argument("--source")
    failures.add_argument("--limit", type=int, default=20)

    export = sub.add_parser("export", parents=[common], help="导出素材元数据为 JSONL")
    export.add_argument("--out", required=True, help="输出文件路径")
    export.add_argument("--source")
    export.add_argument("--media")
    export.add_argument("--status")
    export.add_argument("--limit", type=int, default=1000)

    tool = sub.add_parser("tool", parents=[common], help="调用 Agent 工具接口")
    tool.add_argument("name", nargs="?", help=f"工具名：{', '.join(TOOL_SPECS)}")
    tool.add_argument("args", nargs="?", default="{}", help="JSON 参数；'-' 表示从 stdin 读取")
    tool.add_argument("--list", action="store_true", help="列出全部工具定义")

    return parser


def _add_search_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--sources", help="来源，逗号分隔（默认全部可用）")
    parser.add_argument("--media", default="video", help="video,image,audio（可逗号分隔）")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if getattr(args, "verbose", 0) else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    try:
        settings = Settings.from_env(
            home=getattr(args, "home", None),
            config_file=getattr(args, "config", None),
        )
        runtime = Runtime.create(settings)
    except Exception as exc:
        print(f"初始化失败：{exc}", file=sys.stderr)
        return 2
    try:
        return _dispatch(args, runtime)
    except KeyboardInterrupt:  # pragma: no cover
        print("已中断", file=sys.stderr)
        return 130
    except Exception as exc:
        if getattr(args, "json", False):
            print(json.dumps({"ok": False, "error": str(exc), "error_code": exc.__class__.__name__},
                             ensure_ascii=False, indent=2))
        else:
            print(f"错误：{exc}", file=sys.stderr)
        LOGGER.debug("命令失败", exc_info=True)
        return 1
    finally:
        runtime.close()


def _dispatch(args: argparse.Namespace, runtime: Runtime) -> int:
    command = args.command
    as_json = bool(getattr(args, "json", False))
    pipeline = MaterialPipeline(runtime)

    if command == "init":
        runtime.settings.ensure_dirs()
        info = {
            "home": str(runtime.settings.home),
            "db_path": str(runtime.settings.db_path),
            "library_dir": str(runtime.settings.library_dir),
            "cache_dir": str(runtime.settings.cache_dir),
        }
        _emit(as_json, info, lambda d: "\n".join(f"{k}: {v}" for k, v in d.items()))
        return 0

    if command == "config":
        summary = runtime.settings.summary()
        _emit(as_json, summary, lambda d: json.dumps(d, ensure_ascii=False, indent=2))
        return 0

    if command == "sources":
        sources = describe_sources(runtime.ctx)
        if as_json:
            print(json.dumps({"ok": True, "sources": sources}, ensure_ascii=False, indent=2))
        else:
            print(f"{'来源':<18} {'可用':<4} {'媒体类型':<20} 说明")
            for item in sources:
                mark = "✓" if item["available"] else "✗"
                print(
                    f"{item['name']:<18} {mark:<4} {','.join(item['media_types']):<20} "
                    f"{item['reason']}"
                )
                if not item["available"] and item.get("hint"):
                    print(f"{'':<18} {'':<4} 提示：{item['hint']}")
        return 0

    if command == "stats":
        stats = runtime.store.stats()
        _emit(as_json, stats, _format_stats)
        return 0

    if command == "plan":
        media = _media_list(args.media)
        plan = runtime.planner.plan(args.request, media_types=media, max_specs=args.max_specs)
        if as_json:
            print(json.dumps({"ok": True, **plan.to_dict()}, ensure_ascii=False, indent=2))
        else:
            print(f"需求：{plan.request}")
            for spec in plan.specs:
                print(f"  [{spec.language}/{spec.media_type}] {spec.text}")
            for note in plan.notes:
                print(f"  · {note}")
        return 0

    if command == "search":
        report, _materials = pipeline.search(
            args.request,
            sources=_split(args.sources),
            media_types=_media_list(args.media),
            limit=args.limit,
        )
        _print_report(report, as_json=as_json, show_queries=args.show_queries)
        return 0

    if command == "run":
        report = pipeline.run(
            args.request,
            sources=_split(args.sources),
            media_types=_media_list(args.media),
            limit=args.limit,
            max_downloads=args.max_downloads,
            quality=args.quality,
            prefer_format=args.prefer_format,
            dry_run=args.dry_run,
        )
        _print_report(report, as_json=as_json, show_queries=False)
        return 0

    if command == "list":
        materials = runtime.store.list_materials(
            source=args.source,
            media_type=args.media,
            status=args.status,
            query=args.query,
            limit=args.limit,
            offset=args.offset,
        )
        if as_json:
            print(json.dumps({"ok": True, "count": len(materials),
                              "items": [m.to_dict() for m in materials]},
                             ensure_ascii=False, indent=2))
        else:
            _print_materials(materials)
        return 0

    if command == "show":
        material = runtime.store.get(args.material_id)
        if material is None:
            print(f"本地库中不存在素材：{args.material_id}", file=sys.stderr)
            return 1
        print(json.dumps({"ok": True, "material": material.to_dict()}, ensure_ascii=False, indent=2))
        return 0

    if command == "license":
        material = runtime.store.get(args.material_id)
        if material is None:
            print(f"本地库中不存在素材：{args.material_id}", file=sys.stderr)
            return 1
        payload = check_material_license(material, intended_use=args.intended_use)
        if as_json:
            print(json.dumps({"ok": True, **payload}, ensure_ascii=False, indent=2))
        else:
            lic = payload["license"]
            assessment = payload["assessment"]
            print(f"素材：{payload['title']}（{payload['material_id']}）")
            print(f"许可：{lic['name']}  {lic.get('url') or ''}")
            allowed = assessment["allowed"]
            print("商用判断：" + ("允许" if allowed is True else "不允许" if allowed is False else "需人工确认"))
            for reason in assessment["reasons"]:
                print(f"  · {reason}")
            for action in assessment["required_actions"]:
                print(f"  → {action}")
        return 0

    if command == "failures":
        failures = runtime.store.list_failures(source=args.source, limit=args.limit)
        if as_json:
            print(json.dumps({"ok": True, "failures": failures}, ensure_ascii=False, indent=2))
        else:
            if not failures:
                print("暂无失败记录")
            for item in failures:
                print(
                    f"[{item['created_at']}] {item['source']}/{item['stage']} "
                    f"target={truncate(str(item['target']), 40)} "
                    f"attempts={item['attempts']} error={truncate(item['error'], 120)}"
                )
        return 0

    if command == "export":
        materials = runtime.store.list_materials(
            source=args.source, media_type=args.media, status=args.status, limit=args.limit
        )
        out = Path(args.out).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            for material in materials:
                fh.write(json.dumps(material.to_dict(), ensure_ascii=False) + "\n")
        print(json.dumps({"ok": True, "path": str(out), "count": len(materials)}, ensure_ascii=False))
        return 0

    if command == "tool":
        if args.list:
            print(json.dumps({"ok": True, "tools": TOOL_SPECS}, ensure_ascii=False, indent=2))
            return 0
        if not args.name:
            print("请提供工具名，或使用 --list 查看全部工具", file=sys.stderr)
            return 2
        raw = sys.stdin.read() if args.args == "-" else args.args
        try:
            tool_args = json.loads(raw or "{}")
        except json.JSONDecodeError as exc:
            print(f"参数不是合法 JSON：{exc}", file=sys.stderr)
            return 2
        result = call_tool(args.name, tool_args, toolbox=Toolbox(runtime))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("ok") else 1

    print(f"未知命令：{command}", file=sys.stderr)
    return 2


# ---------- 输出 ----------


def _emit(as_json: bool, payload: dict[str, Any], human: Any) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(human(payload) if callable(human) else human)


def _print_report(report: PipelineReport, *, as_json: bool, show_queries: bool) -> None:
    payload = report.to_dict()
    if as_json:
        print(json.dumps({"ok": True, **payload}, ensure_ascii=False, indent=2))
        return
    counts = payload["counts"]
    print(
        f"需求：{report.request}\n"
        f"命中 {counts['found']} / 新增 {counts['new']} / 去重 {counts['duplicates']} / "
        f"下载 {counts['downloaded']} / 失败 {counts['failed']}"
    )
    if show_queries:
        queries = (payload.get("plan") or {}).get("queries") or []
        print("检索词：" + "；".join(q["text"] for q in queries[:8]))
    _print_materials([Material.from_dict(m) for m in payload["materials"]])
    if report.downloads:
        print("\n已下载：")
        for item in report.downloads:
            if item.get("status") == "downloaded":
                print(f"  ✓ {item['material_id']} → {item['path']}")
            elif item.get("status") == "duplicate":
                print(f"  = {item['material_id']} 内容重复：{item.get('duplicate_of')}")
    if report.failures:
        print("\n失败记录：")
        for item in report.failures:
            print(f"  ✗ {item['source']}/{item['stage']} {truncate(item['error'], 100)}")
    for note in report.notes:
        print(f"· {note}")


def _print_materials(materials: list[Material]) -> None:
    if not materials:
        print("（无素材）")
        return
    header = f"{'#':<3} {'来源':<16} {'类型':<6} {'标题':<30} {'时长':<8} {'分辨率':<11} {'许可':<22} 状态"
    print(header)
    for index, material in enumerate(materials, start=1):
        duration = _format_duration(material.duration)
        resolution = material.resolution or "-"
        print(
            f"{index:<3} {material.source:<16} {material.media_type:<6} "
            f"{truncate(material.title, 28):<30} {duration:<8} {resolution:<11} "
            f"{truncate(material.license.name, 20):<22} {material.status}"
        )


def _format_duration(value: float | None) -> str:
    if not value:
        return "-"
    seconds = int(value)
    return f"{seconds // 60}:{seconds % 60:02d}"


def _format_stats(stats: dict[str, Any]) -> str:
    lines = [
        f"素材总数：{stats['materials']}（已下载 {stats['downloaded']}，失败记录 {stats['failures']}）",
        f"占用空间：{stats['downloaded_bytes'] / (1024 * 1024):.1f} MB",
        "按来源：" + ", ".join(f"{k}={v}" for k, v in stats["by_source"].items()),
        "按状态：" + ", ".join(f"{k}={v}" for k, v in stats["by_status"].items()),
        "按类型：" + ", ".join(f"{k}={v}" for k, v in stats["by_media_type"].items()),
    ]
    return "\n".join(lines)


def _split(value: str | None) -> list[str] | None:
    if not value:
        return None
    return [v.strip() for v in value.split(",") if v.strip()] or None


def _media_list(value: str | None) -> list[str]:
    return _split(value) or ["video"]


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
