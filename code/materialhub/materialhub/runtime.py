"""运行上下文：把配置、数据库、适配器与检索词规划器组装在一起。"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .adapters import AdapterContext, BaseAdapter, create_adapters
from .config import Settings
from .querygen import LLMQueryPlanner, QuerySpec, RuleQueryPlanner, build_planner
from .store import Store


@dataclass
class Runtime:
    settings: Settings
    store: Store
    ctx: AdapterContext
    planner: RuleQueryPlanner | LLMQueryPlanner
    _adapters: dict[str, BaseAdapter] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        settings: Settings | None = None,
        *,
        llm: Any = None,
        logger: logging.Logger | None = None,
    ) -> "Runtime":
        settings = settings or Settings.from_env()
        settings.ensure_dirs()
        ctx = AdapterContext(settings, logger=logger)
        return cls(
            settings=settings,
            store=Store(settings.db_path),
            ctx=ctx,
            planner=build_planner(llm),
        )

    def adapters(self, names: Iterable[str] | None = None) -> dict[str, BaseAdapter]:
        names = list(names) if names else None
        if names:
            return create_adapters(names, self.ctx)
        if not self._adapters:
            self._adapters = create_adapters(None, self.ctx)
        return self._adapters

    def get_adapter(self, name: str) -> BaseAdapter:
        cached = self._adapters.get(name)
        if cached is not None:
            return cached
        adapter = create_adapters([name], self.ctx)[name]
        self._adapters[name] = adapter
        return adapter

    def plan(
        self,
        request: str,
        *,
        media_types: Iterable[str] = ("video",),
        max_specs: int = 8,
    ) -> list[QuerySpec]:
        plan = self.planner.plan(request, media_types=media_types, max_specs=max_specs)
        return plan.specs

    def close(self) -> None:
        self.store.close()


def default_home() -> Path:
    return Settings.from_env().home
