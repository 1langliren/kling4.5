"""下载与画质选择。"""

from __future__ import annotations

from typing import Any

from .models import Material, Variant


def select_variant(
    material: Material,
    *,
    quality: str = "best",
    prefer_format: str | None = None,
) -> Variant | None:
    """按 `quality`（best / smallest / 1080 / 720p）与格式偏好选择 variant。

    若按格式过滤后为空，则退回全部候选，避免因格式偏好导致无素材可取。
    """
    variants = [v for v in material.all_variants() if v.url]
    if not variants:
        return None
    if prefer_format:
        wanted = prefer_format.lower().split("/")[-1].lstrip(".")
        aliases = {wanted, "jpg" if wanted == "jpeg" else wanted}
        matched = [v for v in variants if (v.format or "").lower().lstrip(".") in aliases]
        if matched:
            variants = matched

    def dim(v: Variant) -> tuple[int, int, int]:
        return (v.height or 0, v.width or 0, v.size_bytes or 0)

    normalized = str(quality).strip().lower()
    if normalized in ("best", "max", "highest", ""):
        return max(variants, key=dim)
    if normalized in ("smallest", "min", "lowest"):
        return min(variants, key=lambda v: (v.height or 0) or 10**9)
    try:
        target = int(normalized.replace("p", "").replace("k", "000"))
    except ValueError:
        return max(variants, key=dim)
    target = 2160 if target >= 4000 else target  # 4k -> 2160 近似处理
    candidates = [v for v in variants if 0 < (v.height or 0) <= target]
    if candidates:
        return max(candidates, key=dim)
    return min(variants, key=lambda v: abs((v.height or 0) - target))


def quality_report(material: Material) -> list[dict[str, Any]]:
    return [v.to_dict() for v in material.all_variants()]
