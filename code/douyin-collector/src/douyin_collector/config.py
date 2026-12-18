"""配置加载：TOML 配置文件 + 环境变量覆盖。

Cookie 只从环境变量或受限权限文件读取，不会写入任何输出。
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .errors import ConfigError

DEFAULT_CONFIG_NAME = "config.toml"


def _env_bool(name: str) -> bool | None:
    value = os.environ.get(name)
    if value is None or value == "":
        return None
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_float(name: str) -> float | None:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return None
    try:
        return float(value)
    except ValueError as exc:
        raise ConfigError(f"环境变量 {name} 必须是数字") from exc


def _env_int(name: str) -> int | None:
    value = _env_float(name)
    return None if value is None else int(value)


@dataclass
class UpstreamConfig:
    home: str = ""
    python: str = ""
    host: str = "127.0.0.1"
    port: int = 5555
    server_url: str = ""
    startup_timeout: float = 40.0


@dataclass
class RequestConfig:
    min_interval: float = 4.0
    max_interval: float = 8.0
    concurrency: int = 1
    max_retries: int = 3
    timeout: float = 30.0
    backoff_base: float = 2.0


@dataclass
class CollectConfig:
    max_pages: int = 1
    page_size: int = 10
    max_items: int = 20
    with_comments: bool = False
    comment_pages: int = 1
    comment_count: int = 20
    download_media: bool = False
    max_media_mb: int = 200


@dataclass
class OutputConfig:
    dir: str = "data"
    resume: bool = True


@dataclass
class SecurityConfig:
    cookie_env: str = "DOUYIN_COOKIE"
    cookie_file: str = ""


@dataclass
class LoggingConfig:
    level: str = "INFO"


@dataclass
class Config:
    upstream: UpstreamConfig = field(default_factory=UpstreamConfig)
    request: RequestConfig = field(default_factory=RequestConfig)
    collect: CollectConfig = field(default_factory=CollectConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    source: Path | None = None

    @property
    def out_dir(self) -> Path:
        return Path(self.output.dir).expanduser().resolve()

    @property
    def server_url(self) -> str:
        if self.upstream.server_url:
            return self.upstream.server_url.rstrip("/")
        return f"http://{self.upstream.host}:{self.upstream.port}"

    @property
    def external_server(self) -> bool:
        return bool(self.upstream.server_url)

    def cookie(self) -> str:
        """读取 Cookie；只从文件或环境变量获取，绝不落盘或打印。"""
        if self.security.cookie_file:
            path = Path(self.security.cookie_file).expanduser()
            try:
                return path.read_text(encoding="utf-8").strip()
            except OSError as exc:
                raise ConfigError(f"无法读取 Cookie 文件 {path}: {exc.strerror}") from exc
        return os.environ.get(self.security.cookie_env, "").strip()


def _apply(section: Any, values: dict) -> None:
    for key, value in values.items():
        if not hasattr(section, key):
            raise ConfigError(f"未知配置项: {type(section).__name__}.{key}")
        if value is None:
            continue
        expected = type(getattr(section, key))
        if expected is bool and not isinstance(value, bool):
            raise ConfigError(f"配置项 {key} 需要布尔值")
        if expected is int and (not isinstance(value, int) or isinstance(value, bool)):
            raise ConfigError(f"配置项 {key} 需要整数")
        if expected is float and not isinstance(value, (int, float)):
            raise ConfigError(f"配置项 {key} 需要数字")
        if expected is str and not isinstance(value, str):
            raise ConfigError(f"配置项 {key} 需要字符串")
        setattr(section, key, expected(value) if expected is float else value)


def find_config_path(explicit: str | None) -> Path | None:
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise ConfigError(f"配置文件不存在: {path}")
        return path
    env_path = os.environ.get("DOUYIN_COLLECTOR_CONFIG", "").strip()
    if env_path:
        path = Path(env_path).expanduser()
        if not path.is_file():
            raise ConfigError(f"环境变量 DOUYIN_COLLECTOR_CONFIG 指向的文件不存在: {path}")
        return path
    default = Path.cwd() / DEFAULT_CONFIG_NAME
    return default if default.is_file() else None


def load_config(explicit: str | None = None) -> Config:
    config = Config()
    path = find_config_path(explicit)
    if path:
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"配置文件 TOML 解析失败: {exc}") from exc
        unknown = set(data) - {"upstream", "request", "collect", "output", "security", "logging"}
        if unknown:
            raise ConfigError(f"配置文件包含未知分区: {', '.join(sorted(unknown))}")
        for name in ("upstream", "request", "collect", "output", "security", "logging"):
            if name in data:
                if not isinstance(data[name], dict):
                    raise ConfigError(f"配置分区 [{name}] 格式错误")
                _apply(getattr(config, name), data[name])
        config.source = path

    _apply_env(config)
    _validate(config)
    return config


def _apply_env(config: Config) -> None:
    env = os.environ
    if value := env.get("DOUYIN_UPSTREAM_HOME"):
        config.upstream.home = value
    if value := env.get("DOUYIN_UPSTREAM_PYTHON"):
        config.upstream.python = value
    if value := env.get("DOUYIN_SERVER_URL"):
        config.upstream.server_url = value
    if (value := _env_int("DOUYIN_UPSTREAM_PORT")) is not None:
        config.upstream.port = value
    if value := env.get("DOUYIN_OUT_DIR"):
        config.output.dir = value
    if (value := _env_int("DOUYIN_MAX_ITEMS")) is not None:
        config.collect.max_items = value
    if (value := _env_int("DOUYIN_MAX_PAGES")) is not None:
        config.collect.max_pages = value
    if (value := _env_int("DOUYIN_CONCURRENCY")) is not None:
        config.request.concurrency = value
    if (value := _env_int("DOUYIN_MAX_RETRIES")) is not None:
        config.request.max_retries = value
    if (value := _env_float("DOUYIN_MIN_INTERVAL")) is not None:
        config.request.min_interval = value
    if (value := _env_float("DOUYIN_MAX_INTERVAL")) is not None:
        config.request.max_interval = value
    if (value := _env_bool("DOUYIN_DOWNLOAD_MEDIA")) is not None:
        config.collect.download_media = value
    if value := env.get("DOUYIN_COOKIE_ENV"):
        config.security.cookie_env = value
    if value := env.get("DOUYIN_COOKIE_FILE"):
        config.security.cookie_file = value
    if value := env.get("DOUYIN_LOG_LEVEL"):
        config.logging.level = value


def _validate(config: Config) -> None:
    if config.request.min_interval < 0 or config.request.max_interval < config.request.min_interval:
        raise ConfigError("request.min_interval/max_interval 取值非法")
    if config.request.concurrency < 1:
        raise ConfigError("request.concurrency 必须 >= 1")
    if config.request.max_retries < 1:
        raise ConfigError("request.max_retries 必须 >= 1")
    if config.collect.page_size < 5:
        raise ConfigError("collect.page_size 必须 >= 5（上游限制）")
    if config.collect.max_items < 1:
        raise ConfigError("collect.max_items 必须 >= 1")
    if not 1 <= config.upstream.port <= 65535:
        raise ConfigError("upstream.port 取值非法")
    if config.external_server and not config.upstream.server_url.startswith(("http://", "https://")):
        raise ConfigError("upstream.server_url 需要以 http:// 或 https:// 开头")
