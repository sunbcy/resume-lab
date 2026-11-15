"""全局配置"""

import os
from pathlib import Path


def _load_dotenv() -> None:
    """轻量加载 backend/.env，避免新增 python-dotenv 依赖。

    环境变量优先级高于 .env 文件（setdefault）。
    """
    path = Path(__file__).resolve().parent.parent / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()


def _normalize_proxy_env() -> None:
    """规避 httpx 在 ALL_PROXY=socks5 且未安装 socksio 时的全局失败。

    本机常见代理软件会同时设置 ALL_PROXY=socks5 与 HTTP(S)_PROXY=http。
    httpx 遇到 socks 代理但缺少 socksio 会直接抛错，连本地回环请求都发不出去。
    这里移除 socks 形式的 ALL_PROXY，保留 HTTP_PROXY/HTTPS_PROXY（httpx 原生支持）。
    """
    for key in ("ALL_PROXY", "all_proxy"):
        if os.environ.get(key, "").lower().startswith("socks"):
            os.environ.pop(key, None)


_normalize_proxy_env()

# GitHub raw 地址模板：用户的同名仓库下存放 resume.json
GITHUB_RAW_TEMPLATE = (
    "https://raw.githubusercontent.com/{user}/{user}/{branch}/resume.json"
)

# 服务端缓存时间（秒）
CACHE_TTL = 300

# 请求超时（秒）
REQUEST_TIMEOUT = 10

# 支持的语言
SUPPORTED_LANGS = ("zh_CN", "en_US")

# ==================== AI 简历分析 ====================
# 采用 OpenAI 兼容协议，可指向 OpenAI / DeepSeek / 通义 / Moonshot / 本地 Ollama 等
AI_API_KEY = os.getenv("AI_API_KEY", "")
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
AI_MODEL = os.getenv("AI_MODEL", "gpt-4o-mini")
AI_TIMEOUT = float(os.getenv("AI_TIMEOUT", "120"))

# Qwen3 等推理模型默认输出大量 thinking，导致分析极慢且 JSON 不稳定。
# 开启后在用户提示前加 /no_think 关闭思考；切到 DeepSeek 等模型时应设为 false。
AI_NO_THINK = os.getenv("AI_NO_THINK", "").strip().lower() in ("1", "true", "yes")

# 强制结构化 JSON 输出（Ollama / DeepSeek 等支持 response_format 的端点）。
# 端点不支持时后端会自动去掉该参数重试，可安全默认开启。
AI_JSON_MODE = os.getenv("AI_JSON_MODE", "true").strip().lower() in (
    "1",
    "true",
    "yes",
)
# 结构化分析用低温度，减少模型自由发挥导致的 JSON 破损
AI_TEMPERATURE = float(os.getenv("AI_TEMPERATURE", "0.1"))

# ===== 云端模型（公开服务使用；上面的本地 Ollama 仅作开发/兜底）=====
# 官方当前模型名为 deepseek-flash / deepseek-v4-pro（deepseek-chat 为旧名）
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv(
    "DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1"
).rstrip("/")
AI_FREE_MODEL = os.getenv("AI_FREE_MODEL", "deepseek-flash")
AI_PAID_MODEL = os.getenv("AI_PAID_MODEL", "deepseek-v4-pro")
AI_CLOUD_TIMEOUT = float(os.getenv("AI_CLOUD_TIMEOUT", "120"))

# 管理接口令牌（发放 24h 通行证 / 兑换码核销）；未配置时接口自动禁用
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")

# 实时行业检索：tavily（需 TAVILY_API_KEY）/ ddg（无需 key，best-effort）/ none
SEARCH_PROVIDER = os.getenv("SEARCH_PROVIDER", "ddg").strip().lower()
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
SEARCH_TIMEOUT = float(os.getenv("SEARCH_TIMEOUT", "10"))
SEARCH_MAX_RESULTS = int(os.getenv("SEARCH_MAX_RESULTS", "5"))
