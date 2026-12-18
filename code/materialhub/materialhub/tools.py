"""供 Agent 调用的工具接口（纯 JSON 输入/输出）。

每个工具都返回 `{"ok": true/false, ...}`，失败时带 `error` 与 `error_code`，
不抛异常，方便 LLM/Agent 直接消费。
"""

from __future__ import annotations

from typing import Any

from .license import check_material_license, license_from_cc, license_from_url
from .models import Material
from .pipeline import MaterialPipeline
from .runtime import Runtime

TOOL_SPECS: dict[str, dict[str, Any]] = {
    "search_materials": {
        "description": "按自然语言需求生成检索词，跨多个平台并发检索素材并入库；可选同时下载。",
        "input": {
            "request": {"type": "string", "required": True, "description": "视频/图片/音乐需求描述"},
            "sources": {"type": "array", "items": "string", "description": "限定来源，默认全部可用来源"},
            "media_types": {"type": "array", "items": "string", "enum": ["video", "image", "audio"], "default": ["video"]},
            "limit_per_source": {"type": "integer", "default": 10, "description": "每个来源每检索词返回条数"},
            "download": {"type": "boolean", "default": False, "description": "是否立即下载"},
            "max_downloads": {"type": "integer", "default": 3, "description": "最多下载数量"},
            "quality": {"type": "string", "default": "best", "description": "best/smallest/1080/720"},
            "prefer_format": {"type": "string", "description": "偏好格式，如 mp4/jpg"},
            "max_results": {"type": "integer", "default": 50, "description": "返回素材条数上限"},
        },
        "output": {
            "ok": "boolean",
            "request": "string",
            "queries": "array",
            "counts": "object",
            "materials": "array",
            "downloads": "array",
            "failures": "array",
        },
    },
    "fetch_material": {
        "description": "下载指定素材（material_id 来自 search_materials / list_materials）。",
        "input": {
            "material_id": {"type": "string", "required": True, "description": "形如 bilibili:BV1xx 的素材 ID"},
            "quality": {"type": "string", "default": "best"},
            "prefer_format": {"type": "string"},
        },
        "output": {"ok": "boolean", "material_id": "string", "path": "string", "sha256": "string", "size_bytes": "integer", "license": "object"},
    },
    "list_materials": {
        "description": "查询本地素材库（已入库的元数据与下载状态）。",
        "input": {
            "source": {"type": "string"},
            "media_type": {"type": "string", "enum": ["video", "image", "audio"]},
            "status": {"type": "string", "enum": ["new", "downloaded", "duplicate", "failed"]},
            "query": {"type": "string", "description": "标题/标签模糊匹配"},
            "limit": {"type": "integer", "default": 20},
            "offset": {"type": "integer", "default": 0},
        },
        "output": {"ok": "boolean", "items": "array", "count": "integer"},
    },
    "check_license": {
        "description": "查询素材的许可与使用限制；也可直接解析给定的许可文本/URL。",
        "input": {
            "material_id": {"type": "string", "description": "与 license_text/license_url 二选一"},
            "license_text": {"type": "string"},
            "license_url": {"type": "string"},
            "intended_use": {"type": "string", "default": "commercial", "enum": ["commercial", "internal", "editorial", "personal"]},
        },
        "output": {"ok": "boolean", "license": "object", "assessment": "object", "required_actions": "array"},
    },
    "get_material": {
        "description": "获取单条素材的完整元数据。",
        "input": {"material_id": {"type": "string", "required": True}},
        "output": {"ok": "boolean", "material": "object"},
    },
    "plan_queries": {
        "description": "只做需求→检索词规划，不访问任何平台。",
        "input": {
            "request": {"type": "string", "required": True},
            "media_types": {"type": "array", "items": "string", "default": ["video"]},
            "max_specs": {"type": "integer", "default": 8},
        },
        "output": {"ok": "boolean", "queries": "array", "notes": "array"},
    },
    "list_sources": {
        "description": "列出所有来源适配器及当前可用性（含缺失的环境变量提示）。",
        "input": {},
        "output": {"ok": "boolean", "sources": "array"},
    },
    "list_failures": {
        "description": "查看最近的失败记录（检索/下载/可用性检查）。",
        "input": {"source": {"type": "string"}, "limit": {"type": "integer", "default": 20}},
        "output": {"ok": "boolean", "failures": "array"},
    },
}


class Toolbox:
    def __init__(self, runtime: Runtime) -> None:
        self.runtime = runtime
        self.pipeline = MaterialPipeline(runtime)

    # ---------- 工具实现 ----------

    def search_materials(self, args: dict[str, Any]) -> dict[str, Any]:
        request = str(args.get("request") or "").strip()
        if not request:
            return _error("request 不能为空", "invalid_argument")
        media_types = _media_types(args.get("media_types"), default=["video"])
        sources = _str_list(args.get("sources"))
        limit = _clamp(args.get("limit_per_source", 10), 1, 50)
        max_results = _clamp(args.get("max_results", 50), 1, 500)
        download = bool(args.get("download", False))
        max_downloads = _clamp(args.get("max_downloads", 3), 0, 30)
        quality = str(args.get("quality") or "best")
        prefer_format = args.get("prefer_format")
        try:
            if download:
                report = self.pipeline.run(
                    request,
                    sources=sources,
                    media_types=media_types,
                    limit=limit,
                    max_downloads=max_downloads,
                    quality=quality,
                    prefer_format=prefer_format,
                )
            else:
                report, _materials = self.pipeline.search(
                    request, sources=sources, media_types=media_types, limit=limit
                )
        except Exception as exc:  # 参数/配置错误统一转结构化错误
            return _error(str(exc), exc.__class__.__name__)
        payload = report.to_dict()
        payload["queries"] = (payload.get("plan") or {}).get("queries") or []
        materials = payload.get("materials") or []
        payload["materials"] = [_summary(m) for m in materials[:max_results]]
        payload["materials_total"] = len(materials)
        payload["ok"] = True
        return payload

    def fetch_material(self, args: dict[str, Any]) -> dict[str, Any]:
        material_id = str(args.get("material_id") or "").strip()
        material = self.runtime.store.get(material_id)
        if material is None:
            return _error(f"本地库中不存在素材 {material_id}，请先 search_materials", "unknown_material")
        adapter = self.runtime.get_adapter(material.source)
        availability = adapter.availability()
        if not availability.available:
            return _error(f"{material.source} 不可用：{availability.reason}", "adapter_unavailable")
        quality = str(args.get("quality") or "best")
        prefer_format = args.get("prefer_format")
        try:
            result = self.pipeline._download_one(adapter, material, quality, prefer_format)  # noqa: SLF001
        except Exception as exc:
            return _error(str(exc), exc.__class__.__name__)
        entry, failure = result
        if failure is not None:
            return _error(failure["error"], "download_failed", extra={"failure": failure})
        record = self.runtime.store.get(material_id) or material
        return {
            "ok": True,
            "material_id": material_id,
            "status": (entry or {}).get("status"),
            "path": (entry or {}).get("path"),
            "sha256": (entry or {}).get("sha256"),
            "size_bytes": (entry or {}).get("size_bytes"),
            "variant": (entry or {}).get("variant"),
            "license": record.license.to_dict(),
            "license_summary": record.license.summary(),
            "duplicate_of": (entry or {}).get("duplicate_of"),
        }

    def list_materials(self, args: dict[str, Any]) -> dict[str, Any]:
        limit = _clamp(args.get("limit", 20), 1, 100)
        offset = max(0, int(args.get("offset") or 0))
        items = self.runtime.store.list_materials(
            source=args.get("source"),
            media_type=args.get("media_type"),
            status=args.get("status"),
            query=args.get("query"),
            limit=limit,
            offset=offset,
        )
        return {"ok": True, "count": len(items), "items": [_summary(m) for m in items]}

    def check_license(self, args: dict[str, Any]) -> dict[str, Any]:
        intended_use = str(args.get("intended_use") or "commercial")
        material_id = args.get("material_id")
        if material_id:
            material = self.runtime.store.get(str(material_id))
            if material is None:
                return _error(f"本地库中不存在素材 {material_id}", "unknown_material")
            payload = check_material_license(material, intended_use=intended_use)
            payload["ok"] = True
            return payload
        text = args.get("license_text")
        url = args.get("license_url")
        if not text and not url:
            return _error("需要提供 material_id 或 license_text/license_url", "invalid_argument")
        license_obj = license_from_cc(str(text), str(url) if url else None) if text else license_from_url(str(url))
        if license_obj is None:
            return _error(f"无法解析许可：{text}", "license_unparsed")
        from .license import assess

        assessment = assess(license_obj, intended_use=intended_use)
        return {
            "ok": True,
            "license": license_obj.to_dict(),
            "assessment": assessment.to_dict(),
            "required_actions": assessment.required_actions,
            "intended_use": intended_use,
        }

    def get_material(self, args: dict[str, Any]) -> dict[str, Any]:
        material_id = str(args.get("material_id") or "")
        material = self.runtime.store.get(material_id)
        if material is None:
            return _error(f"本地库中不存在素材 {material_id}", "unknown_material")
        return {"ok": True, "material": material.to_dict()}

    def plan_queries(self, args: dict[str, Any]) -> dict[str, Any]:
        request = str(args.get("request") or "").strip()
        if not request:
            return _error("request 不能为空", "invalid_argument")
        media_types = _media_types(args.get("media_types"), default=["video"])
        max_specs = _clamp(args.get("max_specs", 8), 1, 20)
        try:
            plan = self.runtime.planner.plan(request, media_types=media_types, max_specs=max_specs)
        except Exception as exc:
            return _error(str(exc), exc.__class__.__name__)
        return {"ok": True, **plan.to_dict()}

    def list_sources(self, args: dict[str, Any]) -> dict[str, Any]:
        from .adapters import describe_sources

        return {"ok": True, "sources": describe_sources(self.runtime.ctx)}

    def list_failures(self, args: dict[str, Any]) -> dict[str, Any]:
        limit = _clamp(args.get("limit", 20), 1, 200)
        failures = self.runtime.store.list_failures(source=args.get("source"), limit=limit)
        return {"ok": True, "count": len(failures), "failures": failures}


def call_tool(
    name: str,
    args: dict[str, Any] | None = None,
    *,
    runtime: Runtime | None = None,
    toolbox: Toolbox | None = None,
) -> dict[str, Any]:
    """Agent 入口：`call_tool("search_materials", {...})`。"""
    if toolbox is None:
        if runtime is None:
            raise RuntimeError("call_tool 需要 runtime 或 toolbox")
        toolbox = Toolbox(runtime)
    spec = TOOL_SPECS.get(name)
    if spec is None:
        return _error(f"未知工具：{name}（可用：{', '.join(TOOL_SPECS)}）", "unknown_tool")
    method = getattr(toolbox, name, None)
    if method is None:  # pragma: no cover - 定义不一致
        return _error(f"工具 {name} 未实现", "not_implemented")
    return method(args or {})


def list_tools() -> list[dict[str, Any]]:
    return [{"name": name, **spec} for name, spec in TOOL_SPECS.items()]


# ---------- 辅助 ----------


def _summary(material: Material | dict[str, Any]) -> dict[str, Any]:
    if isinstance(material, dict):
        return {
            "material_id": material.get("uid"),
            "source": material.get("source"),
            "media_type": material.get("media_type"),
            "title": material.get("title"),
            "page_url": material.get("page_url"),
            "author": material.get("author"),
            "published_at": material.get("published_at"),
            "duration": material.get("duration"),
            "resolution": material.get("resolution"),
            "tags": material.get("tags"),
            "license": (material.get("license") or {}).get("name"),
            "license_summary": _license_summary(material.get("license") or {}),
            "local_path": material.get("local_path"),
            "status": material.get("status"),
        }
    return _summary(material.to_dict())


def _license_summary(license_dict: dict[str, Any]) -> str:
    from .models import License

    return License.from_dict(license_dict).summary()


def _media_types(value: Any, *, default: list[str]) -> list[str]:
    if not value:
        return list(default)
    items = [str(v) for v in (value if isinstance(value, list) else [value])]
    allowed = [v for v in items if v in ("video", "image", "audio")]
    return allowed or list(default)


def _str_list(value: Any) -> list[str] | None:
    if not value:
        return None
    items = [str(v).strip() for v in (value if isinstance(value, list) else str(value).split(","))]
    return [v for v in items if v] or None


def _clamp(value: Any, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = low
    return max(low, min(high, number))


def _error(message: str, code: str, *, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = {"ok": False, "error": message, "error_code": code}
    if extra:
        payload.update(extra)
    return payload


def call_tool_specs() -> dict[str, dict[str, Any]]:
    return {name: spec for name, spec in TOOL_SPECS.items()}
