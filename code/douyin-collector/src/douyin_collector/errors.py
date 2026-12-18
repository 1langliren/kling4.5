"""异常类型：区分“上游业务失败”和“可重试的传输失败”。"""


class CollectorError(Exception):
    """采集工具自身的可预期错误。"""


class ConfigError(CollectorError):
    """配置缺失或非法。"""


class UpstreamError(CollectorError):
    """上游调用失败。"""


class UpstreamUnavailable(UpstreamError):
    """上游服务不可达或未就绪。"""


class UpstreamHTTPError(UpstreamError):
    """上游返回非 2xx 状态码。"""

    def __init__(self, status_code: int, message: str = ""):
        self.status_code = status_code
        super().__init__(f"HTTP {status_code} {message}".strip())


class UpstreamDataError(UpstreamError):
    """上游返回 200 但没有数据（多为未登录、Cookie 失效、风控或参数错误）。"""
