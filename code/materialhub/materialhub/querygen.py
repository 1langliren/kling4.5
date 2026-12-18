"""需求 → 检索词生成。

默认使用可解释的规则规划器（中英词表 + 媒体类型模板），
也可以注入 LLM 回调（`LLMQueryPlanner`）生成更自然的检索词。
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from .models import MEDIA_TYPES

LOGGER = logging.getLogger("materialhub.querygen")

# 紧凑的领域词表：用于抽取英文检索词与标签（可扩展）
GLOSSARY: dict[str, str] = {
    "城市": "city", "夜景": "night", "航拍": "aerial", "空镜": "b-roll",
    "科技": "technology", "未来": "futuristic", "产品": "product", "手机": "smartphone",
    "汽车": "car", "自然": "nature", "山": "mountain", "海": "ocean", "森林": "forest",
    "沙漠": "desert", "天空": "sky", "云": "clouds", "雨": "rain", "雪": "snow",
    "阳光": "sunlight", "日落": "sunset", "日出": "sunrise", "夜晚": "night",
    "人物": "people", "人像": "portrait", "女性": "woman", "男性": "man", "儿童": "child",
    "办公室": "office", "商务": "business", "团队": "team", "咖啡": "coffee",
    "美食": "food", "街道": "street", "建筑": "architecture", "室内": "interior",
    "慢动作": "slow motion", "延时": "timelapse", "转场": "transition", "动效": "motion graphics",
    "广告": "advertising", "宣传片": "promo", "开场": "intro", "背景": "background",
    "音乐": "music", "氛围": "ambient", "节奏": "upbeat", "轻柔": "soft", "电子": "electronic",
    "钢琴": "piano", "吉他": "guitar", "情绪": "emotional", "紧张": "tension",
    "品牌": "brand", "机械臂": "robotic arm", "工厂": "factory", "实验室": "laboratory",
    "极简": "minimal", "复古": "retro", "赛博朋克": "cyberpunk", "霓虹": "neon",
    "粒子": "particles", "光效": "light effects", "抽象": "abstract", "纹理": "texture",
    "旅行": "travel", "运动": "sport", "健身": "fitness", "医疗": "medical",
    "教育": "education", "金融": "finance", "数据": "data", "图表": "chart",
    "4k": "4k", "高清": "hd", "竖屏": "vertical", "横屏": "horizontal",
}

# 需求描述里的填充词，生成检索词时剔除
FILLERS = [
    "帮我", "请", "需要", "想要", "做一条", "做一个", "生成", "制作", "找一些", "找几个",
    "一些", "一段", "一个", "一条", "视频需求", "视频", "素材", "画面", "镜头", "风格",
    "用于", "关于", "主题", "内容", "要求", "希望", "风格是", "适合", "的",
]

TEMPLATES: dict[str, dict[str, list[str]]] = {
    "video": {
        "zh": ["{core}", "{core} 4K 实拍素材"],
        "en": ["{core} 4k stock footage", "{core} cinematic footage"],
    },
    "image": {
        "zh": ["{core} 高清图片"],
        "en": ["{core} photo high resolution", "{core} stock photo"],
    },
    "audio": {
        "zh": ["{core} 背景音乐"],
        "en": ["{core} background music"],
    },
}

_PUNCT = re.compile(r"[\s,，。；;、/|+()（）\[\]【】<>《》\"'“”‘’!！?？:：\-—_]+")
_DURATION = re.compile(r"\d+\s*(?:秒|s|分钟|min)")
_STANDALONE_NUMBER = re.compile(r"(?<![a-zA-Z])\d+(?![a-zA-Z])")


@dataclass(frozen=True)
class QuerySpec:
    text: str
    language: str = "zh"
    media_type: str = "video"
    tags: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "language": self.language,
            "media_type": self.media_type,
            "tags": list(self.tags),
        }


@dataclass
class QueryPlan:
    request: str
    specs: list[QuerySpec] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    planner: str = "rule"

    def to_dict(self) -> dict[str, Any]:
        return {
            "request": self.request,
            "planner": self.planner,
            "queries": [s.to_dict() for s in self.specs],
            "notes": self.notes,
        }

    def for_language(self, language: str) -> list[QuerySpec]:
        return [s for s in self.specs if s.language == language]


def normalize_request(text: str) -> str:
    return unicodedata.normalize("NFKC", (text or "").strip())


def extract_terms(request: str) -> tuple[str, list[str], list[tuple[str, str]]]:
    """返回 (中文核心词, 标签, 英文词对)。"""
    text = normalize_request(request).lower()
    matched: list[tuple[str, str]] = []
    consumed = text
    for zh in sorted(GLOSSARY, key=len, reverse=True):
        if zh in consumed:
            matched.append((zh, GLOSSARY[zh]))
            consumed = consumed.replace(zh, " ")
    cleaned = _DURATION.sub(" ", text)
    for filler in FILLERS:
        cleaned = cleaned.replace(filler, " ")
    cleaned = _PUNCT.sub(" ", cleaned)
    cleaned = _STANDALONE_NUMBER.sub(" ", cleaned)
    core = re.sub(r"\s+", " ", cleaned).strip()
    if not core:
        core = " ".join(zh for zh, _ in matched) or normalize_request(request)[:48]
    core = core[:48]
    tags: list[str] = [zh for zh, _ in matched]
    latin = re.findall(r"[a-zA-Z]{2,}", text)
    tags.extend(t for t in latin if t not in tags)
    return core, tags, matched


class RuleQueryPlanner:
    name = "rule"

    def __init__(self, *, variants_per_language: int = 2) -> None:
        self.variants_per_language = max(1, variants_per_language)

    def plan(
        self,
        request: str,
        *,
        media_types: Iterable[str] = ("video",),
        max_specs: int = 8,
    ) -> QueryPlan:
        request = normalize_request(request)
        if not request:
            raise ValueError("检索需求不能为空")
        plan = QueryPlan(request=request, planner=self.name)
        core, tags, matched = extract_terms(request)
        english = " ".join(dict.fromkeys(en for _, en in matched)) if matched else ""
        duration = _DURATION.search(request)
        if duration:
            plan.notes.append(f"识别到时长线索：{duration.group(0)}（检索阶段仅作备注）")

        seen: set[str] = set()
        for media_type in media_types:
            if media_type not in MEDIA_TYPES:
                continue
            templates = TEMPLATES[media_type]
            for language, source_core in (("zh", core), ("en", english)):
                if not source_core:
                    continue
                for template in templates.get(language, [])[: self.variants_per_language]:
                    text = _compose(template, source_core)
                    key = text.lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    plan.specs.append(
                        QuerySpec(
                            text=text,
                            language=language,
                            media_type=media_type,
                            tags=tuple(tags[:8]),
                        )
                    )
                    if len(plan.specs) >= max_specs:
                        break
                if len(plan.specs) >= max_specs:
                    break
            if len(plan.specs) >= max_specs:
                break
        if not english:
            plan.notes.append("未命中英文词表，仅生成中文检索词（可接入 LLM 规划器提升效果）")
        else:
            plan.notes.append("英文检索词来自内置词表：" + ", ".join(en for _, en in matched))
        return plan


LLMCallable = Callable[[str], str]

_PROMPT = """你是 AI 视频素材检索专家。请把下面的视频需求转换成跨平台素材检索词。
需求：{request}
媒体类型：{media_types}

要求：
1. 输出 JSON，格式：{{"queries": [{{"text": "...", "language": "zh|en", "media_type": "video|image|audio"}}]}}
2. 中文 2-3 条、英文 2-3 条；英文用于 Pexels/Pixabay 等国际素材库。
3. 检索词应是名词短语（场景/主体/光线/风格），不要包含「帮我找」等口语。
4. 只输出 JSON，不要解释。"""


class LLMQueryPlanner:
    """把任意 LLM 调用封装成规划器；失败时回退到规则规划器。"""

    name = "llm"

    def __init__(
        self,
        llm: LLMCallable,
        *,
        fallback: RuleQueryPlanner | None = None,
        max_specs: int = 8,
    ) -> None:
        self.llm = llm
        self.fallback = fallback or RuleQueryPlanner()
        self.max_specs = max_specs

    def plan(
        self,
        request: str,
        *,
        media_types: Iterable[str] = ("video",),
        max_specs: int | None = None,
    ) -> QueryPlan:
        media_list = [m for m in media_types if m in MEDIA_TYPES] or ["video"]
        limit = max_specs or self.max_specs
        prompt = _PROMPT.format(request=normalize_request(request), media_types=", ".join(media_list))
        try:
            raw = self.llm(prompt)
            payload = _parse_json(raw)
            specs = _specs_from_payload(payload, media_list)
            if not specs:
                raise ValueError("LLM 未返回有效检索词")
        except Exception as exc:
            LOGGER.warning("LLM 检索词规划失败，回退规则规划器：%s", exc)
            plan = self.fallback.plan(request, media_types=media_list, max_specs=limit)
            plan.notes.append(f"LLM 规划失败已回退：{exc}")
            return plan
        specs = specs[:limit]
        plan = QueryPlan(request=normalize_request(request), planner=self.name, specs=specs)
        plan.notes.append("检索词由 LLM 生成，已做结构化校验")
        return plan


def _compose(template: str, core: str) -> str:
    """模板填充并去掉与核心词重复的尾部词（如「…背景音乐」+「背景音乐」）。"""
    text = template.format(core=core).strip()
    tokens: list[str] = []
    for token in text.split():
        lowered = token.lower()
        if any(lowered in existing.lower() for existing in tokens):
            continue
        tokens.append(token)
    return " ".join(tokens).strip()


def _parse_json(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    text = str(raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"```$", "", text.strip())
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("响应不是 JSON 对象")
    return json.loads(text[start : end + 1])


def _specs_from_payload(payload: dict[str, Any], media_types: list[str]) -> list[QuerySpec]:
    items = payload.get("queries")
    if not isinstance(items, list):
        return []
    specs: list[QuerySpec] = []
    seen: set[str] = set()
    for item in items:
        if isinstance(item, str):
            item = {"text": item}
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "").strip()
        if not text or text.lower() in seen:
            continue
        media_type = str(item.get("media_type") or media_types[0])
        if media_type not in media_types:
            media_type = media_types[0]
        language = str(item.get("language") or ("zh" if re.search(r"[\u4e00-\u9fff]", text) else "en"))
        if language not in ("zh", "en"):
            language = "en" if re.search(r"[a-zA-Z]", text) else "zh"
        seen.add(text.lower())
        specs.append(QuerySpec(text=text[:120], language=language, media_type=media_type))
    return specs


def build_planner(llm: LLMCallable | None = None) -> RuleQueryPlanner | LLMQueryPlanner:
    return LLMQueryPlanner(llm) if llm else RuleQueryPlanner()
