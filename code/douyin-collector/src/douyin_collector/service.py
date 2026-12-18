"""采集流程编排：搜索 / 主页 / 单作品 / 评论。"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from pathlib import Path

from .client import UpstreamClient
from .config import Config
from .downloader import MediaDownloader
from .normalize import normalize_comment, normalize_work
from .writers import COMMENT_FIELDS, WORK_FIELDS, DatasetWriter

SORT_TYPES = {"general": 0, "likes": 1, "latest": 2}
PUBLISH_TIMES = {"any": 0, "day": 1, "week": 7, "half-year": 180}


@dataclass
class RunStats:
    works_received: int = 0
    works_new: int = 0
    works_duplicate: int = 0
    works_invalid: int = 0
    comments_received: int = 0
    comments_new: int = 0
    downloaded: int = 0
    download_failed: int = 0
    errors: list[str] = field(default_factory=list)


class Collector:
    def __init__(self, config: Config, client: UpstreamClient, logger: logging.Logger):
        self.config = config
        self.client = client
        self.logger = logger
        out_dir = config.out_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        self.out_dir = out_dir
        self.works = DatasetWriter(out_dir, "works", WORK_FIELDS, "work_id", resume=config.output.resume)
        self.comments = DatasetWriter(
            out_dir, "comments", COMMENT_FIELDS, "comment_id", resume=config.output.resume
        )
        self.stats = RunStats()
        self.semaphore = asyncio.Semaphore(config.request.concurrency)
        self.downloader = (
            MediaDownloader(
                out_dir / "media",
                timeout=config.request.timeout,
                max_retries=config.request.max_retries,
                max_bytes=config.collect.max_media_mb * 1024 * 1024,
                logger=logger,
            )
            if config.collect.download_media
            else None
        )

    def close(self) -> None:
        self.works.close()
        self.comments.close()

    # ---------- 作品 ----------
    async def ingest_works(
        self,
        items: list[dict],
        *,
        source: str,
        max_items: int,
        with_comments: bool,
        download: bool,
    ) -> None:
        self.stats.works_received += len(items)
        pending_comments: list[str] = []
        scanned = 0
        for item in items:
            if self.stats.works_new >= max_items or scanned >= max_items * 5:
                break
            scanned += 1
            record = normalize_work(item, source=source)
            if not record["work_id"]:
                self.stats.works_invalid += 1
                self.logger.warning("跳过缺少作品 ID 的返回项")
                continue
            if self.works.is_known(record["work_id"]):
                self.stats.works_duplicate += 1
                self.logger.info("跳过已采集作品: %s", record["work_id"])
                continue
            if download and self.downloader is not None:
                await self._download(record)
            self.works.add(record)
            self.stats.works_new += 1
            self.logger.info(
                "已采集作品 %s（%s）%s",
                record["work_id"],
                record["author_nickname"] or "未知作者",
                record["desc"][:40],
            )
            if with_comments:
                pending_comments.append(record["work_id"])
        if pending_comments:
            await asyncio.gather(*(self._fetch_comments(work_id, "comment") for work_id in pending_comments))

    async def _download(self, record: dict) -> None:
        media_type = record.get("media_type") or ""
        if media_type and "图集" in media_type:
            self.logger.info("作品 %s 为图集，跳过视频下载", record["work_id"])
            return
        assert self.downloader is not None
        path, status = await self.downloader.download(record["media_url"], record["work_id"])
        record["video_path"] = path
        record["download_status"] = status
        if status == "downloaded":
            self.stats.downloaded += 1
        elif status == "failed":
            self.stats.download_failed += 1

    async def _fetch_comments(self, work_id: str, source: str) -> None:
        async with self.semaphore:
            try:
                items = await self.client.comments(
                    work_id,
                    pages=self.config.collect.comment_pages,
                    count=self.config.collect.comment_count,
                )
            except Exception as exc:  # noqa: BLE001 - 单条失败不影响整体
                self.logger.warning("获取评论失败 %s: %s", work_id, exc)
                self.stats.errors.append(f"{work_id}: {exc}")
                return
        self.stats.comments_received += len(items)
        for item in items:
            record = normalize_comment(item, work_id=work_id, source=source)
            if not record["comment_id"]:
                continue
            if self.comments.add(record):
                self.stats.comments_new += 1

    # ---------- 命令入口 ----------
    async def search(
        self,
        keyword: str,
        *,
        channel: str,
        pages: int,
        count: int,
        sort: str,
        publish_time: str,
        max_items: int,
        with_comments: bool,
        download: bool,
    ) -> None:
        self.logger.info("搜索关键词「%s」 channel=%s pages=%s count=%s", keyword, channel, pages, count)
        if channel == "video":
            items = await self.client.search_video(
                keyword,
                pages=pages,
                count=count,
                sort_type=SORT_TYPES[sort],
                publish_time=PUBLISH_TIMES[publish_time],
            )
        else:
            items = await self.client.search_general(
                keyword,
                pages=pages,
                count=count,
                sort_type=SORT_TYPES[sort],
                publish_time=PUBLISH_TIMES[publish_time],
            )
        self.logger.info("上游返回 %s 条搜索结果", len(items))
        await self.ingest_works(
            items,
            source=f"search:{keyword}",
            max_items=max_items,
            with_comments=with_comments,
            download=download,
        )

    async def account(
        self,
        sec_uid: str,
        *,
        tab: str,
        pages: int,
        count: int,
        max_items: int,
        with_comments: bool,
        download: bool,
    ) -> None:
        self.logger.info("采集账号 %s tab=%s pages=%s count=%s", sec_uid, tab, pages, count)
        items = await self.client.account(sec_uid, tab=tab, pages=pages, count=count)
        self.logger.info("上游返回 %s 条账号作品", len(items))
        await self.ingest_works(
            items,
            source=f"account:{sec_uid}",
            max_items=max_items,
            with_comments=with_comments,
            download=download,
        )

    async def video(
        self,
        work_id: str,
        *,
        with_comments: bool,
        download: bool,
    ) -> None:
        self.logger.info("采集单条作品 %s", work_id)
        item = await self.client.detail(work_id)
        await self.ingest_works(
            [item],
            source=f"video:{work_id}",
            max_items=1,
            with_comments=with_comments,
            download=download,
        )

    async def comments_only(self, work_id: str, *, pages: int, count: int) -> None:
        self.logger.info("采集作品 %s 的评论 pages=%s count=%s", work_id, pages, count)
        items = await self.client.comments(work_id, pages=pages, count=count)
        self.stats.comments_received += len(items)
        for item in items:
            record = normalize_comment(item, work_id=work_id, source=f"comment:{work_id}")
            if record["comment_id"] and self.comments.add(record):
                self.stats.comments_new += 1

    def summary(self) -> str:
        lines = [
            f"搜索结果/作品返回: {self.stats.works_received}",
            f"新写入作品: {self.stats.works_new}（重复跳过 {self.stats.works_duplicate}，无效 {self.stats.works_invalid}）",
            f"评论返回: {self.stats.comments_received}，新写入评论: {self.stats.comments_new}",
        ]
        if self.downloader is not None:
            lines.append(f"视频下载成功: {self.stats.downloaded}，失败: {self.stats.download_failed}")
        if self.stats.errors:
            lines.append(f"部分失败: {len(self.stats.errors)} 项（详见日志）")
        lines.append(f"输出目录: {Path(self.out_dir)}")
        return "\n".join(lines)
