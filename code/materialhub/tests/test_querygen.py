from __future__ import annotations

import pytest

from materialhub.querygen import (
    LLMQueryPlanner,
    QueryPlan,
    RuleQueryPlanner,
    extract_terms,
)


def test_rule_plan_generates_zh_and_en_queries():
    plan = RuleQueryPlanner().plan("一条 30 秒的城市夜景航拍空镜，用于科技产品广告")
    assert isinstance(plan, QueryPlan)
    texts = [spec.text for spec in plan.specs]
    assert len(texts) == len(set(texts))
    zh = [s for s in plan.specs if s.language == "zh"]
    en = [s for s in plan.specs if s.language == "en"]
    assert zh and en
    assert any("城市夜景" in s.text for s in zh)
    assert any("city" in s.text for s in en)
    assert all(s.media_type == "video" for s in plan.specs)
    assert any("时长线索" in note for note in plan.notes)


def test_rule_plan_respects_media_types_and_limits():
    plan = RuleQueryPlanner().plan(
        "轻柔钢琴背景音乐", media_types=["audio"], max_specs=2
    )
    assert len(plan.specs) <= 2
    assert all(s.media_type == "audio" for s in plan.specs)

    image_plan = RuleQueryPlanner().plan("城市夜景", media_types=["image"], max_specs=4)
    assert image_plan.specs
    assert all(s.media_type == "image" for s in image_plan.specs)
    assert any("高清图片" in s.text for s in image_plan.specs)


def test_rule_plan_without_glossary_hit_falls_back_to_chinese_only():
    plan = RuleQueryPlanner().plan("祖母绿宝石微距特写")
    assert plan.specs
    assert all(s.language == "zh" for s in plan.specs)
    assert any("未命中英文词表" in note for note in plan.notes)


def test_extract_terms_drops_duration_and_fillers():
    core, tags, matched = extract_terms("请帮我做一条 15 秒的城市航拍视频，用于宣传片")
    assert "15" not in core and "秒" not in core
    assert "城市" in core
    assert "城市" in tags
    assert dict(matched)["航拍"] == "aerial"


def test_empty_request_raises():
    with pytest.raises(ValueError):
        RuleQueryPlanner().plan("   ")


def test_llm_planner_parses_json_and_validates():
    def llm(prompt: str) -> str:
        assert "城市夜景" in prompt
        return (
            "```json\n"
            '{"queries": ['
            '{"text": "城市夜景 空镜", "language": "zh", "media_type": "video"},'
            '{"text": "city night b-roll", "language": "en", "media_type": "video"}'
            "]}\n```"
        )

    plan = LLMQueryPlanner(llm).plan("城市夜景")
    assert plan.planner == "llm"
    assert [s.text for s in plan.specs] == ["城市夜景 空镜", "city night b-roll"]


def test_llm_planner_falls_back_on_invalid_output():
    plan = LLMQueryPlanner(lambda _: "抱歉我无法完成").plan("城市夜景 航拍")
    assert plan.planner == "rule"
    assert plan.specs
    assert any("回退" in note for note in plan.notes)


def test_llm_planner_normalizes_language_and_media_type():
    def llm(_: str) -> str:
        return (
            '{"queries": [{"text": "赛博朋克 街景", "language": "xx", "media_type": "audio"}]}'
        )

    plan = LLMQueryPlanner(llm).plan("城市", media_types=["video"])
    assert plan.specs[0].language == "zh"
    assert plan.specs[0].media_type == "video"
