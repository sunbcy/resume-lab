"""模型档位路由：免费档 / 付费档 / 本地开发兜底。

公开服务不应依赖开发者本机的 Ollama（外部访问不到、单并发约 100s/次）。
因此 profile 分为三档，由额度档位决定；未配置云端 key 时才回退 LOCAL，
方便本地开发继续验证整条链路。上线前必须配置 DEEPSEEK_API_KEY。
"""

from dataclasses import dataclass
from typing import Any, Dict

from . import config


@dataclass(frozen=True)
class ProviderProfile:
    name: str
    base_url: str
    api_key: str
    model: str
    timeout: float
    no_think: bool
    json_mode: bool
    search: bool

    def public(self) -> Dict[str, Any]:
        return {"name": self.name, "model": self.model, "search": self.search}


LOCAL = ProviderProfile(
    name="local",
    base_url=config.AI_BASE_URL,
    api_key=config.AI_API_KEY,
    model=config.AI_MODEL,
    timeout=config.AI_TIMEOUT,
    no_think=config.AI_NO_THINK,
    json_mode=config.AI_JSON_MODE,
    search=False,
)

FREE = ProviderProfile(
    name="cloud-free",
    base_url=config.DEEPSEEK_BASE_URL,
    api_key=config.DEEPSEEK_API_KEY,
    model=config.AI_FREE_MODEL,
    timeout=config.AI_CLOUD_TIMEOUT,
    no_think=False,
    json_mode=True,
    search=False,
)

PAID = ProviderProfile(
    name="cloud-paid",
    base_url=config.DEEPSEEK_BASE_URL,
    api_key=config.DEEPSEEK_API_KEY,
    model=config.AI_PAID_MODEL,
    timeout=config.AI_CLOUD_TIMEOUT,
    no_think=False,
    json_mode=True,
    search=True,
)

# P3 月订阅档：Pro/Max 默认同 Pro 模型，可用 AI_PRO_MODEL / AI_MAX_MODEL 区分
PRO = ProviderProfile(
    name="cloud-pro",
    base_url=config.DEEPSEEK_BASE_URL,
    api_key=config.DEEPSEEK_API_KEY,
    model=config.AI_PRO_MODEL,
    timeout=config.AI_CLOUD_TIMEOUT,
    no_think=False,
    json_mode=True,
    search=True,
)

MAX = ProviderProfile(
    name="cloud-max",
    base_url=config.DEEPSEEK_BASE_URL,
    api_key=config.DEEPSEEK_API_KEY,
    model=config.AI_MAX_MODEL,
    timeout=config.AI_CLOUD_TIMEOUT,
    no_think=False,
    json_mode=True,
    search=True,
)


def cloud_ready() -> bool:
    return bool(config.DEEPSEEK_API_KEY)


def get_profile(tier: str) -> ProviderProfile:
    """按额度档位选模型；未配置云端 key 时回退本地（仅开发/自用）"""
    if not cloud_ready():
        return LOCAL
    if tier == "paid":
        return PAID
    if tier == "pro":
        return PRO
    if tier == "max":
        return MAX
    return FREE


def status() -> Dict[str, Any]:
    ready = cloud_ready()
    return {
        "cloudReady": ready,
        "mode": "cloud" if ready else "local-fallback",
        "freeModel": config.AI_FREE_MODEL if ready else config.AI_MODEL,
        "paidModel": config.AI_PAID_MODEL if ready else config.AI_MODEL,
        "warning": ""
        if ready
        else "未配置 DEEPSEEK_API_KEY，当前使用开发者本机模型；公开上线前必须切换",
    }
