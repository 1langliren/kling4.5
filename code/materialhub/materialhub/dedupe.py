"""去重：URL 规范化 + 文件 SHA-256。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Protocol
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .models import Material, STATUS_DUPLICATE

# 常见追踪参数，规范化时剔除，避免同一素材因分享来源不同被重复收录。
TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "utm_id",
    "fbclid", "gclid", "yclid", "spm_id_from", "vd_source", "share_source", "share_medium",
    "share_plat", "share_session_id", "share_tag", "timestamp", "unique_k", "from_spmid",
    "is_from_webapp", "sender_device", "web_id", "source", "from", "refer",
    "msclkid", "igshid", "si", "_hsenc", "_hsmi",
}

_DROP_HOST_PREFIXES = {"www.", "m.", "mobile."}


class _StoreLike(Protocol):
    def find_by_url_key(self, url_key: str) -> Material | None: ...


def normalize_url(url: str) -> str:
    """规范化 URL：小写 scheme/host、去 www/m 前缀、去追踪参数、排序查询、去尾斜杠。"""
    if not url:
        return ""
    text = url.strip()
    if "://" not in text:
        text = "https://" + text
    parts = urlsplit(text)
    scheme = (parts.scheme or "https").lower()
    host = (parts.hostname or "").lower()
    for prefix in _DROP_HOST_PREFIXES:
        if host.startswith(prefix) and host.count(".") > 1:
            host = host[len(prefix):]
            break
    port = parts.port
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        host = f"{host}:{port}"
    path = parts.path or "/"
    while "//" in path:
        path = path.replace("//", "/")
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    pairs = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_")
    ]
    pairs.sort()
    query = urlencode(pairs)
    return urlunsplit((scheme, host, path, query, ""))


def url_key(url: str) -> str:
    return normalize_url(url)


@dataclass
class DedupeResult:
    unique: list[Material] = field(default_factory=list)
    duplicates: list[tuple[Material, str]] = field(default_factory=list)

    @property
    def duplicate_count(self) -> int:
        return len(self.duplicates)


def dedupe_materials(
    materials: Iterable[Material],
    store: _StoreLike | None = None,
    seen_urls: set[str] | None = None,
) -> DedupeResult:
    """按 URL 规范化结果去重；同一批次与历史库都参与判定。

    `seen_urls` 允许上层跨多次调用共享已见集合。
    """
    seen = seen_urls if seen_urls is not None else set()
    result = DedupeResult()
    for material in materials:
        key = url_key(material.page_url or material.download_url or material.uid)
        uid_key = f"uid:{material.uid}"
        if not key:
            key = uid_key
        if key in seen or uid_key in seen:
            material.status = STATUS_DUPLICATE
            material.error = "批内重复"
            result.duplicates.append((material, "batch"))
            continue
        existing = store.find_by_url_key(key) if store is not None else None
        if existing is not None:
            material.status = STATUS_DUPLICATE
            material.error = f"已存在：{existing.uid}"
            result.duplicates.append((material, "existing"))
            seen.add(key)
            seen.add(uid_key)
            continue
        seen.add(key)
        seen.add(uid_key)
        material.extra.setdefault("url_key", key)
        result.unique.append(material)
    return result
