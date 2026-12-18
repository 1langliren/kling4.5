"""适配器注册表：内置模块自动加载 + 第三方 entry point 扩展。"""

from __future__ import annotations

import logging
from typing import Iterable

from ..errors import ConfigError
from .base import AdapterContext, BaseAdapter

LOGGER = logging.getLogger("materialhub.registry")
Registry = dict[str, type[BaseAdapter]]

_REGISTRY: Registry = {}
_LOADED = False

ENTRY_POINT_GROUP = "materialhub.adapters"


def register(cls: type[BaseAdapter]) -> type[BaseAdapter]:
    if not getattr(cls, "name", None) or cls.name == "base":
        raise ConfigError(f"适配器 {cls!r} 缺少合法的 name")
    _REGISTRY[cls.name] = cls
    return cls


def load_plugins(force: bool = False) -> Registry:
    """导入内置适配器，并加载 `materialhub.adapters` entry point。"""
    global _LOADED
    if _LOADED and not force:
        return _REGISTRY
    from .. import adapters as builtin  # noqa: F401  触发内置模块导入

    builtin.load_builtin()
    try:
        from importlib.metadata import entry_points

        eps = entry_points()
        selected = eps.select(group=ENTRY_POINT_GROUP) if hasattr(eps, "select") else eps.get(ENTRY_POINT_GROUP, [])
        for ep in selected:
            try:
                cls = ep.load()
                register(cls)
                LOGGER.debug("已加载外部适配器 %s (%s)", ep.name, ep.value)
            except Exception as exc:  # 第三方插件失败不应影响主流程
                LOGGER.warning("外部适配器 %s 加载失败：%s", ep.name, exc)
    except Exception as exc:  # pragma: no cover - 环境差异
        LOGGER.debug("entry point 扫描跳过：%s", exc)
    _LOADED = True
    return _REGISTRY


def adapter_classes() -> Registry:
    return load_plugins()


def adapter_names() -> list[str]:
    return list(load_plugins())


def create_adapter(name: str, ctx: AdapterContext) -> BaseAdapter:
    registry = load_plugins()
    if name not in registry:
        raise ConfigError(f"未知来源：{name}（可用：{', '.join(registry)}）")
    return registry[name](ctx)


def create_adapters(
    names: Iterable[str] | None, ctx: AdapterContext
) -> dict[str, BaseAdapter]:
    registry = load_plugins()
    selected = list(names) if names else list(registry)
    unknown = [n for n in selected if n not in registry]
    if unknown:
        raise ConfigError(f"未知来源：{', '.join(unknown)}（可用：{', '.join(registry)}）")
    return {name: registry[name](ctx) for name in selected}


def describe_sources(ctx: AdapterContext, names: Iterable[str] | None = None) -> list[dict]:
    result: list[dict] = []
    for name, adapter in create_adapters(names, ctx).items():
        info = adapter.describe()
        try:
            status = adapter.availability()
        except Exception as exc:  # 可用性检查自身失败也要如实展示
            info["available"] = False
            info["reason"] = f"可用性检查异常：{exc}"
        else:
            info["available"] = status.available
            info["reason"] = status.reason
            info["hint"] = status.hint
        result.append(info)
    return result


def reset_registry_for_tests() -> None:
    """仅测试使用：清空注册表。"""
    global _LOADED
    _REGISTRY.clear()
    _LOADED = False
