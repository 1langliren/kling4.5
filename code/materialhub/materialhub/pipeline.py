"""检索 / 去重 / 下载 / 落库 管线。"""

from __future__ import annotations

import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .dedupe import dedupe_materials
from .models import (
    STATUS_DOWNLOADED,
    STATUS_DUPLICATE,
    STATUS_FAILED,
    Material,
    SearchQuery,
)
from .querygen import QueryPlan, QuerySpec
from .runtime import Runtime
from .util import now_iso, safe_filename, sha256_file

LOGGER = logging.getLogger("materialhub.pipeline")


@dataclass
class PipelineReport:
    request: str
    sources: list[str] = field(default_factory=list)
    plan: dict[str, Any] = field(default_factory=dict)
    found: int = 0
    new: int = 0
    duplicates: int = 0
    downloaded: int = 0
    failed: int = 0
    materials: list[dict[str, Any]] = field(default_factory=list)
    downloads: list[dict[str, Any]] = field(default_factory=list)
    failures: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    per_source: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "request": self.request,
            "sources": self.sources,
            "plan": self.plan,
            "counts": {
                "found": self.found,
                "new": self.new,
                "duplicates": self.duplicates,
                "downloaded": self.downloaded,
                "failed": self.failed,
            },
            "materials": self.materials,
            "downloads": self.downloads,
            "failures": self.failures,
            "per_source": self.per_source,
            "notes": self.notes,
        }


class MaterialPipeline:
    def __init__(self, runtime: Runtime) -> None:
        self.runtime = runtime
        self.settings = runtime.settings
        self.store = runtime.store

    # ---------- 检索 ----------

    def plan(self, request: str, media_types: Iterable[str] = ("video",)) -> QueryPlan:
        return self.runtime.planner.plan(request, media_types=list(media_types))

    def search(
        self,
        request: str,
        *,
        sources: Iterable[str] | None = None,
        media_types: Iterable[str] = ("video",),
        limit: int = 10,
        max_workers: int = 6,
        queries_per_source: int = 3,
    ) -> tuple[PipelineReport, list[Material]]:
        media_types = tuple(media_types)
        plan = self.plan(request, media_types)
        requested = list(sources) if sources else list(self.runtime.adapters().keys())
        report = PipelineReport(
            request=request,
            sources=requested,
            plan=plan.to_dict(),
        )
        adapters = self.runtime.adapters(sources)
        searchable: dict[str, Any] = {}
        for name, adapter in adapters.items():
            if not any(adapter.supports(m) for m in media_types):
                report.notes.append(f"{name} 不支持媒体类型 {list(media_types)}，已跳过")
                continue
            availability = adapter.availability()
            if not availability.available:
                reason = availability.reason
                report.notes.append(f"{name} 不可用：{reason}")
                if sources:
                    self.store.record_failure(
                        source=name, stage="availability", target=request, error=reason
                    )
                    report.failures.append(
                        {"source": name, "stage": "availability", "target": request, "error": reason, "attempts": 1}
                    )
                continue
            searchable[name] = adapter
            report.per_source[name] = {"queries": 0, "found": 0, "errors": 0}

        tasks: list[tuple[str, Any, QuerySpec]] = []
        for name, adapter in searchable.items():
            specs = _specs_for(adapter, plan.specs, media_types)[:queries_per_source]
            if not specs:
                report.notes.append(f"{name} 没有匹配的检索词")
                continue
            for spec in specs:
                tasks.append((name, adapter, spec))
                report.per_source[name]["queries"] += 1

        collected: list[Material] = []
        if tasks:
            with ThreadPoolExecutor(max_workers=min(max_workers, len(tasks))) as pool:
                futures = {
                    pool.submit(self._search_one, adapter, spec, request, limit): (name, spec)
                    for name, adapter, spec in tasks
                }
                for future in as_completed(futures):
                    name, spec = futures[future]
                    materials, error = future.result()
                    report.per_source[name]["found"] += len(materials)
                    collected.extend(materials)
                    if error:
                        report.per_source[name]["errors"] += 1
                        report.failures.append(error)
        report.found = len(collected)

        deduped = dedupe_materials(collected, self.store)
        report.duplicates = deduped.duplicate_count
        stored: list[Material] = []
        for material in deduped.unique:
            record, inserted = self.store.upsert_material(material)
            stored.append(record)
            if inserted:
                report.new += 1
            else:
                report.duplicates += 1
        report.materials = [m.to_dict() for m in stored]
        report.failed = len(report.failures)
        report.notes.append(
            f"共 {len(plan.specs)} 条检索词，命中 {report.found} 条，新增 {report.new} 条，"
            f"去重 {report.duplicates} 条"
        )
        return report, stored

    def _search_one(
        self, adapter: Any, spec: QuerySpec, request: str, limit: int
    ) -> tuple[list[Material], dict[str, Any] | None]:
        try:
            materials = adapter.search(
                SearchQuery(
                    text=spec.text,
                    media_type=spec.media_type,
                    limit=limit,
                    language=spec.language,
                    extra={"tags": list(spec.tags), "request": request},
                )
            )
        except Exception as exc:
            entry = self._failure(adapter.name, getattr(exc, "stage", None) or "search", spec.text, exc)
            return [], entry
        self.store.record_search(
            source=adapter.name,
            query=spec.text,
            request=request,
            language=spec.language,
            media_type=spec.media_type,
            result_count=len(materials),
        )
        LOGGER.info("%s 检索「%s」命中 %d 条", adapter.name, spec.text, len(materials))
        return materials, None

    # ---------- 下载 ----------

    def run(
        self,
        request: str,
        *,
        sources: Iterable[str] | None = None,
        media_types: Iterable[str] = ("video",),
        limit: int = 10,
        max_downloads: int = 5,
        quality: str = "best",
        prefer_format: str | None = None,
        dry_run: bool = False,
        max_workers: int = 4,
    ) -> PipelineReport:
        report, materials = self.search(
            request, sources=sources, media_types=media_types, limit=limit
        )
        if dry_run:
            report.notes.append("dry-run：仅检索与入库，未下载文件")
            return report

        candidates = [m for m in materials if m.status != STATUS_DUPLICATE][: max(0, max_downloads)]
        if not candidates:
            report.notes.append("没有可下载的新素材")
            return report
        with ThreadPoolExecutor(max_workers=min(max_workers, len(candidates))) as pool:
            futures = {
                pool.submit(
                    self._download_one,
                    self.runtime.get_adapter(material.source),
                    material,
                    quality,
                    prefer_format,
                ): material
                for material in candidates
            }
            for future in as_completed(futures):
                material = futures[future]
                entry, error = future.result()
                if error:
                    report.failures.append(error)
                    report.notes.append(f"{material.uid} 下载失败：{error['error']}")
                if entry:
                    report.downloads.append(entry)
                    if entry["status"] == STATUS_DOWNLOADED:
                        report.downloaded += 1
                    elif entry["status"] == STATUS_DUPLICATE:
                        report.duplicates += 1
        report.failed = len(report.failures)
        if report.downloads:
            refreshed: list[dict[str, Any]] = []
            for item in report.materials:
                record = self.store.get(item.get("uid", ""))
                refreshed.append(record.to_dict() if record is not None else item)
            report.materials = refreshed
        return report

    def _download_one(
        self,
        adapter: Any,
        material: Material,
        quality: str,
        prefer_format: str | None,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        dest_dir = self.settings.library_dir / material.source / material.media_type
        try:
            fetched = adapter.fetch(
                material, dest_dir, quality=quality, prefer_format=prefer_format
            )
        except Exception as exc:
            message = str(exc)
            self.store.update_download(
                material.uid,
                local_path=None,
                sha256=None,
                size_bytes=None,
                status=STATUS_FAILED,
                error=message,
            )
            entry = self._failure(material.source, "download", material.uid, exc)
            return None, entry

        digest = fetched.sha256 or sha256_file(fetched.path)
        existing = self.store.find_by_sha256(digest)
        if existing is not None and existing.uid != material.uid:
            Path(fetched.path).unlink(missing_ok=True)
            message = f"内容与 {existing.uid} 重复（sha256={digest[:12]}）"
            self.store.update_download(
                material.uid,
                local_path=None,
                sha256=digest,
                size_bytes=fetched.size_bytes,
                status=STATUS_DUPLICATE,
                error=message,
            )
            return {
                "material_id": material.uid,
                "status": STATUS_DUPLICATE,
                "sha256": digest,
                "error": message,
                "duplicate_of": existing.uid,
            }, None

        final_path = self._finalize(material, fetched.path, digest)
        self.store.update_download(
            material.uid,
            local_path=str(final_path),
            sha256=digest,
            size_bytes=fetched.size_bytes,
            status=STATUS_DOWNLOADED,
            error=None,
        )
        record = self.store.get(material.uid)
        if record is not None:
            self._write_sidecar(record, digest)
        return {
            "material_id": material.uid,
            "status": STATUS_DOWNLOADED,
            "path": str(final_path),
            "sha256": digest,
            "size_bytes": fetched.size_bytes,
            "variant": fetched.variant.to_dict() if fetched.variant else None,
        }, None

    def _finalize(self, material: Material, source_path: str, digest: str) -> Path:
        src = Path(source_path)
        target_dir = self.settings.library_dir / material.source / material.media_type
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{safe_filename(material.uid)}{src.suffix or '.bin'}"
        if src.resolve() != target.resolve():
            os.replace(src, target)
        material.local_path = str(target)
        material.sha256 = digest
        return target

    def _write_sidecar(self, record: Material, digest: str) -> None:
        path = Path(record.local_path or "")
        if not path.parent.exists():
            return
        sidecar = path.with_suffix(".json")
        payload = record.to_dict()
        payload.update(
            {
                "sha256": digest,
                "fetched_at": now_iso(),
                "storage": str(path),
                "license_summary": record.license.summary(),
                "usage_policy": "使用前请阅读 license 字段与源站条款；商业用途需自行取得授权。",
            }
        )
        sidecar.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- 失败 ----------

    def _failure(self, source: str, stage: str, target: str, exc: Exception) -> dict[str, Any]:
        attempts = int(getattr(exc, "attempts", 1) or 1)
        message = str(exc) or exc.__class__.__name__
        self.store.record_failure(
            source=source, stage=stage, target=target, error=message, attempts=attempts
        )
        LOGGER.warning("%s %s 失败（%s）：%s", source, stage, target, message)
        return {
            "source": source,
            "stage": stage,
            "target": target,
            "error": message,
            "attempts": attempts,
        }


def _specs_for(adapter: Any, specs: list[QuerySpec], media_types: Iterable[str]) -> list[QuerySpec]:
    supported = [s for s in specs if s.media_type in adapter.media_types]
    preferred = [s for s in supported if s.language in adapter.preferred_languages]
    return preferred or supported
