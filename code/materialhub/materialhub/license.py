"""许可信息：来源默认条款 + Creative Commons 解析 + 使用评估。

这里不做法律判断，只把「平台声明的条款」结构化记录，供人工复核。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .models import License, Material

CC_URL = "https://creativecommons.org/licenses/"

# 平台级默认条款：这些平台上的作品版权归原作者，平台许可仅覆盖「平台自身」，
# 因此默认按「仅内部参考、不得再分发」记录，避免误判为可商用。
PLATFORM_TERMS: dict[str, License] = {
    "douyin": License(
        name="抖音平台条款（版权归原作者）",
        url="https://www.douyin.com/draft/douyin_agreement/douyin_agreement_user.html",
        commercial_use=False,
        derivatives=None,
        attribution_required=True,
        share_alike=None,
        redistribution_allowed=False,
        restrictions=[
            "仅可作内部参考/研究，不得直接商用或再分发",
            "商用需取得原作者书面授权",
            "不得去除水印或绕过平台限制",
        ],
        note="通过 DouK-Downloader 采集，采集前需自行确认平台条款与作者授权。",
    ),
    "bilibili": License(
        name="哔哩哔哩平台条款（版权归原作者）",
        url="https://www.bilibili.com/blackboard/protocal.html",
        commercial_use=False,
        derivatives=None,
        attribution_required=True,
        share_alike=None,
        redistribution_allowed=False,
        restrictions=[
            "仅可作内部参考/研究，不得直接商用或再分发",
            "转载/商用需取得 UP 主授权",
        ],
        note="仅索引公开元数据与封面；视频下载走 yt-dlp，需自行确认授权。",
    ),
    "youtube": License(
        name="YouTube 标准许可（版权归原作者）",
        url="https://www.youtube.com/static?template=terms",
        commercial_use=False,
        derivatives=None,
        attribution_required=True,
        share_alike=None,
        redistribution_allowed=False,
        restrictions=[
            "标准许可仅允许站内观看，下载/再分发需授权",
            "CC BY 标注的视频以其标注为准，需在 check_license 中复核",
        ],
        note="通过 yt-dlp 获取，未绕过付费墙或登录限制。",
    ),
    "pexels": License(
        name="Pexels License",
        url="https://www.pexels.com/license/",
        commercial_use=True,
        derivatives=True,
        attribution_required=False,
        share_alike=False,
        redistribution_allowed=False,
        restrictions=[
            "不得转售未修改的原始素材",
            "不得暗示人物/品牌为产品背书",
            "不得将素材用于敏感或违法用途",
        ],
        note="可用于商业项目，建议保留来源链接以便追溯。",
    ),
    "pixabay": License(
        name="Pixabay Content License",
        url="https://pixabay.com/service/license-summary/",
        commercial_use=True,
        derivatives=True,
        attribution_required=False,
        share_alike=False,
        redistribution_allowed=False,
        restrictions=[
            "不得将原始素材（含轻微修改）作为独立文件转售/再分发",
            "不得暗示人物/品牌背书",
        ],
        note="可用于商业项目；AI 生成内容需遵循平台最新条款。",
    ),
    "internet_archive": License(
        name="Internet Archive 条目许可（逐条判定）",
        url="https://archive.org/about/terms.php",
        commercial_use=None,
        derivatives=None,
        attribution_required=None,
        share_alike=None,
        redistribution_allowed=None,
        restrictions=["条目许可差异大，使用前必须查看条目详情页的许可字段"],
        note="优先读取条目 metadata 中的 licenseurl 字段。",
    ),
    "wikimedia": License(
        name="Wikimedia Commons 文件许可（逐文件判定）",
        url="https://commons.wikimedia.org/wiki/Commons:Licensing",
        commercial_use=None,
        derivatives=None,
        attribution_required=True,
        share_alike=None,
        redistribution_allowed=True,
        restrictions=["必须按文件页要求署名，部分许可要求相同方式共享"],
        note="许可来自文件页 extmetadata 的 LicenseShortName/LicenseUrl。",
    ),
    "unknown": License(name="Unknown", restrictions=["许可未知，禁止商用，需人工确认"]),
}


def platform_license(source: str) -> License:
    preset = PLATFORM_TERMS.get(source, PLATFORM_TERMS["unknown"])
    return License.from_dict(preset.to_dict())


def license_from_cc(text: str | None, url: str | None = None) -> License | None:
    """把 "CC BY-SA 4.0" / "CC0" / "Public domain" 之类文本解析为结构化许可。"""
    if not text:
        return None
    raw = text.strip()
    lowered = raw.lower().replace("_", " ")

    if "cc0" in lowered or "public domain" in lowered or lowered in {"pd", "pdm"}:
        return License(
            name=raw,
            url=url or "https://creativecommons.org/publicdomain/zero/1.0/",
            commercial_use=True,
            derivatives=True,
            attribution_required=False,
            share_alike=False,
            redistribution_allowed=True,
            restrictions=[],
            note="CC0/公有领域，可自由使用。",
        )

    if "gfdl" in lowered:
        return License(
            name=raw,
            url=url or "https://www.gnu.org/licenses/fdl-1.3.html",
            commercial_use=True,
            derivatives=True,
            attribution_required=True,
            share_alike=True,
            redistribution_allowed=True,
            restrictions=["GFDL：衍生作品需以相同许可发布"],
            note="GFDL 与 CC BY-SA 不完全兼容，商用前请复核。",
        )

    match = re.search(r"cc[\s-]*by((?:[\s-]*(?:nc|sa|nd))*)", lowered)
    if not match:
        return License(name=raw, url=url, commercial_use=None, restrictions=["无法识别的许可文本"])
    modifiers = set(re.findall(r"nc|sa|nd", match.group(1)))
    version = re.search(r"(\d\.\d)", lowered)
    version_text = f" {version.group(1)}" if version else ""
    parts = ["BY"] + [m.upper() for m in ("NC" if "nc" in modifiers else "", "SA" if "sa" in modifiers else "", "ND" if "nd" in modifiers else "") if m]
    name = "CC " + "-".join(parts) + version_text
    restrictions = []
    if "nc" in modifiers:
        restrictions.append("禁止商业使用")
    if "nd" in modifiers:
        restrictions.append("禁止修改/演绎")
    if "sa" in modifiers:
        restrictions.append("衍生作品需相同方式共享")
    restrictions.append("必须署名原作者并附许可链接")
    code = "-".join(["by"] + [p.lower() for p in parts[1:]])
    return License(
        name=name,
        url=url or f"{CC_URL}{code}/{version.group(1) if version else '4.0'}/",
        commercial_use="nc" not in modifiers,
        derivatives="nd" not in modifiers,
        attribution_required=True,
        share_alike="sa" in modifiers,
        redistribution_allowed=True,
        restrictions=restrictions,
        note="许可信息来自源站元数据，使用前请核对文件页。",
    )


def license_from_url(url: str | None) -> License:
    """从许可 URL 推断许可（Internet Archive 等以 licenseurl 记录）。"""
    if not url:
        return License(name="Unknown", commercial_use=None, restrictions=["未提供许可信息"])
    lowered = url.lower()
    if "publicdomain/zero" in lowered or "cc0" in lowered:
        return license_from_cc("CC0", url) or License(name="CC0", url=url)
    if "publicdomain" in lowered:
        return license_from_cc("Public domain", url) or License(name="Public domain", url=url)
    match = re.search(r"licenses/([a-z\-]+)/(\d\.\d)?", lowered)
    if match:
        code = match.group(1).replace("-", " ").upper()
        parsed = license_from_cc(f"CC {code} {match.group(2) or ''}".strip(), url)
        if parsed is not None:
            return parsed
    return License(
        name=f"见源站许可页（{url.rsplit('/', 1)[-1] or url}）",
        url=url,
        commercial_use=None,
        restrictions=["许可需人工核对源站页面"],
    )


@dataclass
class LicenseAssessment:
    allowed: bool | None
    reasons: list[str]
    required_actions: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "reasons": self.reasons,
            "required_actions": self.required_actions,
        }


def assess(license: License, *, intended_use: str = "commercial") -> LicenseAssessment:
    """按预期用途评估许可；无法确定时返回 None（需人工确认）。"""
    reasons: list[str] = []
    actions: list[str] = []
    allowed: bool | None = True

    if license.commercial_use is None and intended_use in ("commercial", "ads", "client"):
        allowed = None
        reasons.append("许可未声明是否允许商用，需人工确认")
    elif license.commercial_use is False and intended_use in ("commercial", "ads", "client"):
        allowed = False
        reasons.append("许可明确禁止商业使用")

    if license.attribution_required:
        actions.append("在成片说明/素材清单中署名原作者并附许可链接")
    if license.share_alike:
        actions.append("衍生作品需以相同许可发布（ShareAlike）")
    if license.derivatives is False:
        actions.append("不得修改、剪辑或二次创作")
    if license.redistribution_allowed is False:
        actions.append("不得将原始文件上传到公开素材库或对外分发")
    for restriction in license.restrictions:
        if restriction not in reasons:
            reasons.append(restriction)
    if license.commercial_use and not license.restrictions:
        reasons.append("许可允许商用")

    return LicenseAssessment(allowed=allowed, reasons=reasons, required_actions=actions)


def check_material_license(material: Material, *, intended_use: str = "commercial") -> dict[str, Any]:
    assessment = assess(material.license, intended_use=intended_use)
    return {
        "material_id": material.uid,
        "source": material.source,
        "title": material.title,
        "source_page": material.page_url,
        "license": material.license.to_dict(),
        "assessment": assessment.to_dict(),
        "intended_use": intended_use,
    }
