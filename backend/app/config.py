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
# P3 月订阅模型，默认与 Pro 一致；如供应商有更高档模型可单独指定
AI_PRO_MODEL = os.getenv("AI_PRO_MODEL", AI_PAID_MODEL)
AI_MAX_MODEL = os.getenv("AI_MAX_MODEL", AI_PAID_MODEL)
AI_CLOUD_TIMEOUT = float(os.getenv("AI_CLOUD_TIMEOUT", "120"))

# ==================== 免费版模式 ====================
# true = 剥离订阅/支付/兑换码，保留邮箱/GitHub 登录与云端同步
# 前端构建时把同名的 FREE_MODE 注入为 __FREE_MODE__，隐藏付费入口
FREE_MODE = os.getenv("FREE_MODE", "").strip().lower() in ("1", "true", "yes")
# 免费版限次：0 = 完全不限次（本地自用）；>0 = 24h 滚动窗口最多 N 次（公网推荐 20）
# 注意：设为 >0 时，即使只有本地 Ollama 也会走额度计数
FREE_MODE_LIMIT = max(0, int(os.getenv("FREE_MODE_LIMIT", "0")))
# 部署模式：后端直接托管 frontend/dist 静态文件，Tunnel 只需转发一个端口
SERVE_FRONTEND = os.getenv("SERVE_FRONTEND", "").strip().lower() in ("1", "true", "yes")

# 管理接口令牌（发放 24h 通行证 / 兑换码核销）；未配置时接口自动禁用
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")

# ==================== P1 邮箱验证码登录 ====================
# 默认启用；未配 SMTP 时走 dev 模式（验证码写入后端日志，不阻断开发）
AUTH_ENABLED = os.getenv("AUTH_ENABLED", "true").strip().lower() in ("1", "true", "yes")
# dev 模式下是否在响应中直接回显验证码（方便无 SMTP 自测；生产务必保持 false）
AUTH_DEV_CODE = os.getenv("AUTH_DEV_CODE", "").strip().lower() in ("1", "true", "yes")
# 验证码哈希盐：生产环境应设置为固定随机值，否则重启后旧验证码失效（影响很小）
AUTH_CODE_SALT = os.getenv("AUTH_CODE_SALT", "")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "")

# ==================== P1 GitHub OAuth ====================
GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID", "")
GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET", "")
# 回调地址必须与 GitHub OAuth App 中填写完全一致
GITHUB_CALLBACK_URL = os.getenv(
    "GITHUB_CALLBACK_URL", "http://localhost:5173/api/auth/github/callback"
)
# 授权成功后跳回前端的地址（token 通过 URL fragment 传递，不进服务器日志）
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")

# ==================== P1 成本计价 ====================
# 覆盖默认价格表：{"deepseek-chat":{"input":0.27,"output":1.10}}
PRICING_JSON = os.getenv("PRICING_JSON", "")

# ==================== P3 多档位 / 月订阅 ====================
# 覆盖内置档位表：{"pro_monthly":{"priceCny":49,"monthlyUses":300,"model":"deepseek-v4-pro","search":true}}
PLANS_JSON = os.getenv("PLANS_JSON", "")
# 是否需要管理员审核订单（false = 模拟支付回调后即时生效，用于内测）
ORDER_REQUIRE_APPROVAL = os.getenv("ORDER_REQUIRE_APPROVAL", "").strip().lower() in (
    "1", "true", "yes"
)

# ==================== 真实支付渠道 ====================
# mock = 本地模拟（默认，内测）；paddle = Paddle Billing（个人开发者友好，支持支付宝/微信）
PAYMENT_PROVIDER = os.getenv("PAYMENT_PROVIDER", "mock").strip().lower()
PADDLE_API_KEY = os.getenv("PADDLE_API_KEY", "")
PADDLE_WEBHOOK_SECRET = os.getenv("PADDLE_WEBHOOK_SECRET", "")
PADDLE_SANDBOX = os.getenv("PADDLE_SANDBOX", "true").strip().lower() in (
    "1", "true", "yes"
)
# 支付成功后前端跳回的地址（带 order_no 查询参数）
PAYMENT_RETURN_URL = os.getenv("PAYMENT_RETURN_URL", "http://localhost:5173").rstrip("/")

# ==================== P2 公共安全 ====================
# CORS 允许的来源（逗号分隔）；留空则本机开发放行 localhost:5173，生产必须显式配置
_cors = [x.strip() for x in os.getenv("CORS_ORIGINS", "").split(",") if x.strip()]
CORS_ORIGINS = _cors or ["http://localhost:5173", "http://127.0.0.1:5173"]
# Host 白名单，留空不校验；生产填域名，如 yourdomain.com
ALLOWED_HOSTS = [x.strip() for x in os.getenv("ALLOWED_HOSTS", "").split(",") if x.strip()]
# 是否信任 X-Forwarded-For（仅在反代正确设置时开启）
TRUST_PROXY_HEADERS = os.getenv("TRUST_PROXY_HEADERS", "").strip().lower() in (
    "1", "true", "yes"
)
MAX_BODY_BYTES = int(os.getenv("MAX_BODY_BYTES", str(2 * 1024 * 1024)))  # 2MB
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").strip().lower() in (
    "1", "true", "yes"
)
RATE_WINDOW_SECONDS = int(os.getenv("RATE_WINDOW_SECONDS", "60"))
RATE_GLOBAL = int(os.getenv("RATE_GLOBAL", "120"))
RATE_AUTH = int(os.getenv("RATE_AUTH", "30"))
RATE_AUTH_CODE = int(os.getenv("RATE_AUTH_CODE", "5"))
RATE_AI = int(os.getenv("RATE_AI", "20"))
RATE_AI_REVIEW = int(os.getenv("RATE_AI_REVIEW", "10"))
RATE_SYNC = int(os.getenv("RATE_SYNC", "60"))
RATE_ADMIN = int(os.getenv("RATE_ADMIN", "20"))

# 实时行业检索：tavily（需 TAVILY_API_KEY）/ ddg（无需 key，best-effort）/ none
SEARCH_PROVIDER = os.getenv("SEARCH_PROVIDER", "ddg").strip().lower()
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
SEARCH_TIMEOUT = float(os.getenv("SEARCH_TIMEOUT", "10"))
SEARCH_MAX_RESULTS = int(os.getenv("SEARCH_MAX_RESULTS", "5"))
