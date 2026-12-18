"""核心数据模型：素材、可下载变体、许可信息、检索条件。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from typing import Any

MEDIA_TYPES = ("video", "image", "audio")

STATUS_NEW = "new"
STATUS_DUPLICATE = "duplicate"
STATUS_DOWNLOADED = "downloaded"
STATUS_FAILED = "failed"


@dataclass(slots=True)
class License:
    """规范化后的许可与使用限制。

    三态布尔值：True=允许，False=不允许，None=未声明/需人工确认。
    """

    name: str
    url: str | None = None
    commercial_use: bool | None = None
    derivatives: bool | None = None
    attribution_required: bool | None = None
    share_alike: bool | None = None
    redistribution_allowed: bool | None = None
    restrictions: list[str] = field(default_factory=list)
    note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "License":
        data = data or {}
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})

    def summary(self) -> str:
        def mark(v: bool | None) -> str:
            return "允许" if v is True else "禁止" if v is False else "未声明"

        return (
            f"{self.name}｜商用:{mark(self.commercial_use)}｜署名:"
            f"{'需要' if self.attribution_required else '不需要' if self.attribution_required is False else '未声明'}"
            f"｜衍生:{mark(self.derivatives)}"
        )


@dataclass(slots=True)
class Variant:
    """同一个素材的可选画质/格式。"""

    url: str
    format: str | None = None
    width: int | None = None
    height: int | None = None
    size_bytes: int | None = None
    label: str | None = None

    @property
    def resolution(self) -> str | None:
        if self.width and self.height:
            return f"{self.width}x{self.height}"
        return self.label

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Variant":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})  # type: ignore[attr-defined]


@dataclass(slots=True)
class Material:
    """一条检索到的素材记录。"""

    source: str
    source_id: str
    media_type: str
    title: str
    page_url: str
    download_url: str | None = None
    author: str | None = None
    published_at: str | None = None
    duration: float | None = None
    width: int | None = None
    height: int | None = None
    tags: list[str] = field(default_factory=list)
    license: License = field(default_factory=lambda: License(name="Unknown"))
    variants: list[Variant] = field(default_factory=list)
    description: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    # 下载/入库后回填
    local_path: str | None = None
    sha256: str | None = None
    size_bytes: int | None = None
    status: str = STATUS_NEW
    error: str | None = None

    @property
    def uid(self) -> str:
        return f"{self.source}:{self.source_id}"

    @property
    def resolution(self) -> str | None:
        if self.width and self.height:
            return f"{self.width}x{self.height}"
        return None

    def all_variants(self) -> list[Variant]:
        if self.variants:
            return list(self.variants)
        if self.download_url:
            return [Variant(url=self.download_url)]
        return []

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["uid"] = self.uid
        data["resolution"] = self.resolution
        data["license"] = self.license.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Material":
        payload = dict(data)
        payload.pop("uid", None)
        payload.pop("resolution", None)
        payload["license"] = License.from_dict(payload.get("license"))
        payload["variants"] = [Variant.from_dict(v) for v in payload.get("variants") or []]
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in payload.items() if k in known})

    @classmethod
    def from_row(cls, row: Any) -> "Material":
        """从 SQLite 行构造。"""
        return cls(
            source=row["source"],
            source_id=row["source_id"],
            media_type=row["media_type"],
            title=row["title"],
            page_url=row["page_url"],
            download_url=row["download_url"],
            author=row["author"],
            published_at=row["published_at"],
            duration=row["duration"],
            width=row["width"],
            height=row["height"],
            tags=json.loads(row["tags"] or "[]"),
            license=License.from_dict(json.loads(row["license_json"] or "{}")),
            variants=[Variant.from_dict(v) for v in json.loads(row["variants_json"] or "[]")],
            description=row["description"],
            extra=json.loads(row["extra_json"] or "{}"),
            local_path=row["local_path"],
            sha256=row["sha256"],
            size_bytes=row["size_bytes"],
            status=row["status"],
            error=row["error"],
        )


@dataclass(slots=True)
class SearchQuery:
    text: str
    media_type: str | None = None
    limit: int = 20
    language: str = "zh"
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Availability:
    available: bool
    reason: str
    hint: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class FetchResult:
    path: str
    sha256: str
    size_bytes: int
    variant: Variant | None = None
    content_type: str | None = None
