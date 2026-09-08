"""自定义异常类"""


class SearchError(Exception):
    """搜索相关的基础异常"""


class ConfigError(SearchError):
    """配置相关异常"""


class ProviderError(SearchError):
    """Provider 相关异常"""


class ProviderNotConfigured(ProviderError):
    """Provider 未配置"""


class ProviderMissingKey(ProviderError):
    """Provider 缺少 API Key"""

class ProviderAuthError(ProviderError):
    """Provider 认证失败"""


class ProviderRateLimitError(ProviderError):
    """请求频率超限"""


class ProviderTimeoutError(ProviderError):
    """请求超时"""


class NetworkError(SearchError):
    """网络错误"""
