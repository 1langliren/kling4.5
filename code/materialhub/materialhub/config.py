"""配置读取：环境变量优先，其次可选 TOML 配置文件。

环境变量清单见 README「配置」章节；敏感值不会在日志/CLI 中明文输出。
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from .errors import ConfigError

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

DEFAULT_RATE_LIMITS: dict[str, float] = {
    "douyin": 0.5,
    "bilibili": 0.5,
    "youtube": 0.3,
    "pexels": 3.0,
    "pixabay": 1.5,
    "internet_archive": 0.8,
    "wikimedia": 1.0,
}


def _env(env: Mapping[str, str], *names: str) -> str | None:
    for name in names:
        value = env.get(name)
        if value:
            return value.strip()
    return None


@dataclass
class Settings:
    home: Path
    db_path: Path
    library_dir: Path
    cache_dir: Path
    timeout: float = 25.0
    retries: int = 3
    user_agent: str = DEFAULT_USER_AGENT
    proxy: str | None = None
    rate_limits: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_RATE_LIMITS))

    douk_base_url: str | None = None
    douk_cookie: str | None = None
    douk_token: str | None = None
    bilibili_cookie: str | None = None
    youtube_cookies_file: str | None = None
    pexels_api_key: str | None = None
    pixabay_api_key: str | None = None

    config_source: str | None = None

    # ---------- 构造 ----------

    @classmethod
    def from_env(
        cls,
        env: Mapping[str, str] | None = None,
        *,
        home: str | Path | None = None,
        config_file: str | Path | None = None,
    ) -> "Settings":
        env = dict(os.environ if env is None else env)
        raw_home = home or env.get("MATERIALHUB_HOME") or "~/.materialhub"
        home_path = Path(raw_home).expanduser().resolve()
        cfg_path = Path(config_file).expanduser() if config_file else _find_config(env, home_path)
        cfg: dict[str, Any] = {}
        source: str | None = None
        if cfg_path and cfg_path.is_file():
            try:
                with open(cfg_path, "rb") as fh:
                    cfg = tomllib.load(fh)
            except (OSError, tomllib.TOMLDecodeError) as exc:
                raise ConfigError(f"配置文件无法解析：{cfg_path} ({exc})") from exc
            source = str(cfg_path)

        paths = cfg.get("paths", {})
        db_path = Path(
            env.get("MATERIALHUB_DB")
            or paths.get("db", str(home_path / "index.sqlite3"))
        ).expanduser()
        library_dir = Path(
            env.get("MATERIALHUB_LIBRARY") or paths.get("library", str(home_path / "library"))
        ).expanduser()
        cache_dir = Path(
            env.get("MATERIALHUB_CACHE") or paths.get("cache", str(home_path / "cache"))
        ).expanduser()

        limits = dict(DEFAULT_RATE_LIMITS)
        for key, value in (cfg.get("rate_limits") or {}).items():
            try:
                limits[str(key)] = float(value)
            except (TypeError, ValueError):
                continue
        for key, value in env.items():
            if key.startswith("MATERIALHUB_RPS_"):
                name = key[len("MATERIALHUB_RPS_"):].lower()
                try:
                    limits[name] = float(value)
                except ValueError:
                    continue

        sources = cfg.get("sources", {})

        def pick(env_names: tuple[str, ...], section: str, key: str) -> str | None:
            return _env(env, *env_names) or (sources.get(section) or {}).get(key)

        return cls(
            home=home_path,
            db_path=db_path,
            library_dir=library_dir,
            cache_dir=cache_dir,
            timeout=float(env.get("MATERIALHUB_TIMEOUT", cfg.get("timeout", 25))),
            retries=int(env.get("MATERIALHUB_RETRIES", cfg.get("retries", 3))),
            user_agent=env.get("MATERIALHUB_USER_AGENT") or cfg.get("user_agent") or DEFAULT_USER_AGENT,
            proxy=_env(env, "MATERIALHUB_PROXY") or cfg.get("proxy"),
            rate_limits=limits,
            douk_base_url=pick(("DOUK_BASE_URL", "DOUYIN_API_BASE"), "douyin", "base_url"),
            douk_cookie=pick(("DOUK_COOKIE", "DOUYIN_COOKIE"), "douyin", "cookie"),
            douk_token=pick(("DOUK_API_TOKEN",), "douyin", "token"),
            bilibili_cookie=pick(("BILIBILI_COOKIE",), "bilibili", "cookie"),
            youtube_cookies_file=pick(
                ("YOUTUBE_COOKIES_FILE", "YTDLP_COOKIES", "YOUTUBE_COOKIE"), "youtube", "cookies_file"
            ),
            pexels_api_key=pick(("PEXELS_API_KEY",), "pexels", "api_key"),
            pixabay_api_key=pick(("PIXABAY_API_KEY",), "pixabay", "api_key"),
            config_source=source,
        )

    # ---------- 派生 ----------

    def ensure_dirs(self) -> None:
        for path in (self.home, self.db_path.parent, self.library_dir, self.cache_dir):
            path.mkdir(parents=True, exist_ok=True)

    def rate_limit(self, source: str) -> float:
        return max(0.0, float(self.rate_limits.get(source, 1.0)))

    def download_headers(self, source: str) -> dict[str, str]:
        headers = {"User-Agent": self.user_agent, "Accept": "*/*"}
        if source == "douyin":
            headers["Referer"] = "https://www.douyin.com/"
        elif source == "bilibili":
            headers["Referer"] = "https://www.bilibili.com/"
        return headers

    def summary(self) -> dict[str, Any]:
        """用于 CLI 展示的脱敏配置概览。"""
        return {
            "home": str(self.home),
            "db_path": str(self.db_path),
            "library_dir": str(self.library_dir),
            "cache_dir": str(self.cache_dir),
            "timeout": self.timeout,
            "retries": self.retries,
            "proxy": bool(self.proxy),
            "config_source": self.config_source,
            "credentials": {
                "douyin_base_url": self.douk_base_url,
                "douyin_cookie": _mask(self.douk_cookie),
                "douyin_api_token": _mask(self.douk_token),
                "bilibili_cookie": _mask(self.bilibili_cookie),
                "youtube_cookies_file": self.youtube_cookies_file,
                "pexels_api_key": _mask(self.pexels_api_key),
                "pixabay_api_key": _mask(self.pixabay_api_key),
            },
            "rate_limits": self.rate_limits,
        }


def _mask(value: str | None) -> str | None:
    if not value:
        return None
    if len(value) <= 6:
        return "***"
    return f"{value[:3]}***{value[-2:]}"


def _find_config(env: Mapping[str, str], home: Path) -> Path | None:
    explicit = env.get("MATERIALHUB_CONFIG")
    if explicit:
        return Path(explicit).expanduser()
    for candidate in (home / "config.toml", Path.cwd() / "materialhub.toml"):
        if candidate.is_file():
            return candidate
    return None
