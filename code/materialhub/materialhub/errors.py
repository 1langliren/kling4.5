"""统一异常类型。所有适配器只抛出这里的异常，便于管线统一记录失败。"""

from __future__ import annotations


class MaterialHubError(Exception):
    """项目内所有异常的基类。"""


class ConfigError(MaterialHubError):
    """配置缺失或非法。"""


class AdapterUnavailable(MaterialHubError):
    """适配器缺少依赖/凭据，当前不可用。"""


class AdapterError(MaterialHubError):
    """适配器执行失败（检索、解析或下载）。"""

    def __init__(self, message: str, *, source: str | None = None, stage: str | None = None) -> None:
        super().__init__(message)
        self.source = source
        self.stage = stage


class HTTPStatusError(AdapterError):
    """远端返回了非预期状态码。"""

    def __init__(
        self,
        message: str,
        *,
        status: int,
        url: str,
        source: str | None = None,
        stage: str = "http",
        body: str | None = None,
    ) -> None:
        super().__init__(message, source=source, stage=stage)
        self.status = status
        self.url = url
        self.body = body


class NotFoundError(AdapterError):
    """目标资源不存在或已删除。"""


class LicenseError(MaterialHubError):
    """许可信息缺失或无法判定。"""
