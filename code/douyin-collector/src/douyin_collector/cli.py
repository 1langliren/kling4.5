"""命令行入口。"""

from __future__ import annotations

import argparse
import asyncio
import sys

from . import __version__
from .client import UpstreamClient
from .config import Config, load_config
from .doctor import run_doctor
from .errors import ConfigError, UpstreamDataError, UpstreamError, UpstreamUnavailable
from .limiter import RateLimiter
from .links import extract_sec_uid, extract_work_id, is_short_url
from .logging_setup import setup_logging
from .service import Collector
from .upstream import UpstreamServer

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_DATA = 2
EXIT_CONFIG = 3
EXIT_UPSTREAM = 4
EXIT_INTERRUPT = 130


def _add_global_options(parser: argparse.ArgumentParser, *, suppress: bool = False) -> None:
    default = argparse.SUPPRESS if suppress else None
    parser.add_argument(
        "-c", "--config", default=default, help="配置文件路径（默认 ./config.toml 或 DOUYIN_COLLECTOR_CONFIG）"
    )
    parser.add_argument(
        "--server-url", default=default, help="已启动的上游 Web API 地址，例如 http://127.0.0.1:5555"
    )
    parser.add_argument("--out", dest="out_dir", default=default, help="输出目录（覆盖配置）")
    parser.add_argument(
        "--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], default=default, help="日志级别"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="douyin-collect",
        description="小规模抖音公开内容采集（基于 DouK-Downloader Web API）",
    )
    _add_global_options(parser)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_command(name: str, help_text: str, *, parents: list = ()) -> argparse.ArgumentParser:
        command = sub.add_parser(name, parents=list(parents), help=help_text)
        _add_global_options(command, suppress=True)
        return command

    add_command("doctor", "检查运行前置条件")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--pages", type=int, help="页数上限（覆盖配置）")
    common.add_argument("--count", type=int, help="每页数量（覆盖配置，最小 5）")
    common.add_argument("--max-items", type=int, help="本次最多写入作品数（覆盖配置）")
    common.add_argument("--with-comments", action="store_true", default=None, help="同时采集评论")
    common.add_argument("--download", action="store_true", default=None, help="下载视频文件（默认不下载）")

    search = add_command("search", "关键词搜索公开作品", parents=[common])
    search.add_argument("--keyword", required=True, help="搜索关键词")
    search.add_argument("--channel", choices=["general", "video"], default="general", help="综合 / 视频搜索")
    search.add_argument("--sort", choices=["general", "likes", "latest"], default="general", help="排序方式")
    search.add_argument(
        "--publish-time", choices=["any", "day", "week", "half-year"], default="any", help="发布时间筛选"
    )

    account = add_command("account", "按作者主页采集作品", parents=[common])
    account.add_argument("--sec-uid", help="作者 sec_uid")
    account.add_argument("--url", help="作者主页链接")
    account.add_argument(
        "--tab", choices=["post", "like", "favorite", "collection"], default="post", help="主页作品类型"
    )

    video = add_command("video", "采集单条作品元数据", parents=[common])
    video.add_argument("--url", help="作品链接（支持 v.douyin.com 短链）")
    video.add_argument("--id", dest="work_id", help="作品 ID")

    comments = add_command("comments", "采集单条作品的评论", parents=[common])
    comments.add_argument("--url", help="作品链接（支持 v.douyin.com 短链）")
    comments.add_argument("--id", dest="work_id", help="作品 ID")

    mock = add_command("mock-server", "启动离线 mock 上游（验证流程用）")
    mock.add_argument("--host", default="127.0.0.1")
    mock.add_argument("--port", type=int, default=5599)
    mock.add_argument("--latency", type=float, default=0.0, help="每次请求附加延时（秒）")

    return parser


def _apply_cli_overrides(config: Config, args) -> None:
    if args.server_url:
        config.upstream.server_url = args.server_url
    if args.out_dir:
        config.output.dir = args.out_dir
    if getattr(args, "pages", None) is not None:
        if args.pages < 1:
            raise ConfigError("--pages 必须 >= 1")
        config.collect.max_pages = args.pages
    if getattr(args, "count", None) is not None:
        if args.count < 5:
            raise ConfigError("--count 必须 >= 5（上游限制）")
        config.collect.page_size = args.count
    if getattr(args, "max_items", None) is not None:
        if args.max_items < 1:
            raise ConfigError("--max-items 必须 >= 1")
        config.collect.max_items = args.max_items
    if getattr(args, "with_comments", None):
        config.collect.with_comments = True
    if getattr(args, "download", None):
        config.collect.download_media = True


async def _resolve_work_id(client: UpstreamClient, args) -> str:
    if args.work_id:
        return args.work_id
    if not args.url:
        raise ConfigError("请提供 --url 或 --id")
    url = args.url
    if is_short_url(url):
        print(f"解析短链接: {url}", flush=True)
        url = await client.resolve_share_url(url)
    return extract_work_id(url)


async def _run(args, config: Config, logger) -> str:
    async with UpstreamServer(config, logger):
        limiter = RateLimiter(config.request.min_interval, config.request.max_interval)
        client = UpstreamClient(
            config.server_url,
            timeout=config.request.timeout,
            max_retries=config.request.max_retries,
            limiter=limiter,
            logger=logger,
            backoff_base=config.request.backoff_base,
        )
        collector = Collector(config, client, logger)
        try:
            with_comments = config.collect.with_comments
            download = config.collect.download_media
            max_items = config.collect.max_items
            if args.command == "search":
                await collector.search(
                    args.keyword,
                    channel=args.channel,
                    pages=config.collect.max_pages,
                    count=config.collect.page_size,
                    sort=args.sort,
                    publish_time=args.publish_time,
                    max_items=max_items,
                    with_comments=with_comments,
                    download=download,
                )
            elif args.command == "account":
                if args.sec_uid:
                    sec_uid = args.sec_uid
                elif args.url:
                    url = args.url
                    if is_short_url(url):
                        print(f"解析短链接: {url}", flush=True)
                        url = await client.resolve_share_url(url)
                    sec_uid = extract_sec_uid(url)
                else:
                    raise ConfigError("请提供 --sec-uid 或 --url")
                await collector.account(
                    sec_uid,
                    tab=args.tab,
                    pages=config.collect.max_pages,
                    count=config.collect.page_size,
                    max_items=max_items,
                    with_comments=with_comments,
                    download=download,
                )
            elif args.command == "video":
                work_id = await _resolve_work_id(client, args)
                await collector.video(work_id, with_comments=with_comments, download=download)
            elif args.command == "comments":
                work_id = await _resolve_work_id(client, args)
                await collector.comments_only(
                    work_id,
                    pages=args.pages if args.pages is not None else config.collect.comment_pages,
                    count=args.count if args.count is not None else config.collect.comment_count,
                )
            else:
                raise ConfigError(f"未知命令: {args.command}")
            return collector.summary()
        finally:
            collector.close()
            await client.close()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "mock-server":
        return _run_mock(args)

    try:
        config = load_config(args.config)
        _apply_cli_overrides(config, args)
        if args.log_level:
            config.logging.level = args.log_level
        config.out_dir.mkdir(parents=True, exist_ok=True)
        logger = setup_logging(config.out_dir, config.logging.level)
        if args.command == "doctor":
            return run_doctor(config, logger)
        print(f"douyin-collect {__version__} | 上游: {config.server_url} | 输出: {config.out_dir}", flush=True)
        summary = asyncio.run(_run(args, config, logger))
        print("\n采集完成：\n" + summary, flush=True)
        print(f"\n文件: {config.out_dir / 'works.jsonl'} / works.csv / comments.jsonl / comments.csv", flush=True)
        return EXIT_OK
    except ConfigError as exc:
        print(f"配置错误: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    except UpstreamDataError as exc:
        print(f"上游未返回可用数据: {exc}", file=sys.stderr)
        print("常见原因：Cookie 未配置/已失效、账号未登录、平台风控、关键词无结果。", file=sys.stderr)
        return EXIT_DATA
    except UpstreamUnavailable as exc:
        print(f"上游不可用: {exc}", file=sys.stderr)
        return EXIT_UPSTREAM
    except UpstreamError as exc:
        print(f"上游调用失败: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except ValueError as exc:
        print(f"参数错误: {exc}", file=sys.stderr)
        return EXIT_CONFIG
    except KeyboardInterrupt:
        print("\n已中断", file=sys.stderr)
        return EXIT_INTERRUPT


def _run_mock(args) -> int:
    from .mock_upstream import create_server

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
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
