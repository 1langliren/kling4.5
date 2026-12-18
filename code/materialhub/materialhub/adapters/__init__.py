"""内置适配器加载入口。

`load_builtin()` 只导入模块，注册动作由各模块的 `@register` 完成，
因此新增平台 = 新文件 + 一行导入，核心逻辑不变。
"""

from __future__ import annotations

import importlib

from .base import AdapterContext, BaseAdapter
from .registry import (
    adapter_classes,
    adapter_names,
    create_adapter,
    create_adapters,
    describe_sources,
    load_plugins,
    register,
)

BUILTIN_MODULES = (
    "douyin",
    "bilibili",
    "youtube",
    "pexels",
    "pixabay",
    "internet_archive",
    "wikimedia",
)

_LOADED = False


def load_builtin() -> None:
    global _LOADED
    if _LOADED:
        return
    for module in BUILTIN_MODULES:
        importlib.import_module(f"{__name__}.{module}")
    _LOADED = True


def reset_for_tests() -> None:
    global _LOADED
    _LOADED = False


__all__ = [
    "AdapterContext",
    "BaseAdapter",
    "adapter_classes",
    "adapter_names",
    "create_adapter",
    "create_adapters",
    "describe_sources",
    "load_builtin",
    "load_plugins",
    "register",
]
