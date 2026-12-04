"""P2 公共安全中间件：CORS 收紧 / Host 白名单 / 请求体上限 / 全局与分级限流。

无新增依赖：纯 Starlette 中间件 + 内存滑动窗口计数。
生产多实例时应把限流计数换成 Redis（见 README 说明）。
"""

import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional, Tuple

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from . import config


def client_ip(request: Request) -> str:
    """取客户端 IP；信任 X-Forwarded-For 仅在配置列出可信代理时"""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded and config.TRUST_PROXY_HEADERS:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class HostGuardMiddleware(BaseHTTPMiddleware):
    """限制 Host 头，防 DNS rebinding / Host 头攻击；未配置白名单时放行"""

    async def dispatch(self, request: Request, call_next):
        allowed = config.ALLOWED_HOSTS
        if allowed:
            host = (request.headers.get("host") or "").split(":")[0].lower()
            if host not in {h.lower() for h in allowed}:
                return JSONResponse(status_code=400, content={"detail": "Invalid Host header"})
        return await call_next(request)


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """请求体大小上限：按 Content-Length 快速拒绝，流式兜底计数"""

    async def dispatch(self, request: Request, call_next):
        limit = config.MAX_BODY_BYTES
        length = request.headers.get("content-length")
        if length:
            try:
                if int(length) > limit:
                    return JSONResponse(
                        status_code=413,
                        content={"detail": "请求体过大，请精简简历内容或 JD 后重试"},
                    )
            except ValueError:
                pass
        # 流式兜底：分块读取并计数，超过上限立即拒绝
        if request.method in ("POST", "PUT", "PATCH"):
            body = b""
            async for chunk in request.stream():
                body += chunk
                if len(body) > limit:
                    return JSONResponse(status_code=413, content={"detail": "请求体过大"})
            request._body = body
        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """滑动窗口限流：全局按 IP + 按路径分组（auth/ai/sync/admin）"""

    def __init__(self, app, *args, **kwargs):
        super().__init__(app, *args, **kwargs)
        self._hits: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)

    def _group(self, path: str) -> Optional[str]:
        for prefix, group in (
            ("/api/auth/send-code", "auth_code"),
            ("/api/auth", "auth"),
            ("/api/ai/review", "ai_review"),
            ("/api/ai", "ai"),
            ("/api/sync", "sync"),
            ("/api/admin", "admin"),
        ):
            if path.startswith(prefix):
                return group
        return None

    def _limit(self, group: Optional[str]) -> int:
        if group == "auth_code":
            return config.RATE_AUTH_CODE
        if group == "auth":
            return config.RATE_AUTH
        if group == "ai_review":
            return config.RATE_AI_REVIEW
        if group == "ai":
            return config.RATE_AI
        if group == "sync":
            return config.RATE_SYNC
        if group == "admin":
            return config.RATE_ADMIN
        return config.RATE_GLOBAL

    async def dispatch(self, request: Request, call_next):
        if not config.RATE_LIMIT_ENABLED:
            return await call_next(request)
        path = request.url.path
        if not path.startswith("/api"):
            return await call_next(request)
        group = self._group(path)
        ip = client_ip(request)
        now = time.time()
        key = (ip, group or "global")
        window = self._hits[key]
        cutoff = now - config.RATE_WINDOW_SECONDS
        while window and window[0] <= cutoff:
            window.popleft()
        limit = self._limit(group)
        if len(window) >= limit:
            return JSONResponse(
                status_code=429,
                content={"detail": f"请求过于频繁，请 {config.RATE_WINDOW_SECONDS} 秒后再试"},
                headers={"Retry-After": str(config.RATE_WINDOW_SECONDS)},
            )
        window.append(now)
        return await call_next(request)


class FreeModeMiddleware(BaseHTTPMiddleware):
    """免费版：付费相关路由统一返回 404，避免前端残留入口时暴露接口。

    保留 /api/admin/usage 与 /api/admin/dashboard，供本地实时观测看板使用。
    """

    _PAID_EXACT = {
        "/api/plans",
        "/api/admin/refunds",
        "/api/admin/codes",
        "/api/admin/grant-pass",
    }
    _PAID_PREFIX = (
        "/api/billing/",
        "/api/payments/",
        "/api/admin/orders/",
        "/api/admin/invoices",
    )

    async def dispatch(self, request: Request, call_next):
        path = request.url.path.rstrip("/") or "/"
        if path in self._PAID_EXACT or path.startswith(self._PAID_PREFIX):
            return JSONResponse(
                status_code=404,
                content={"detail": "免费版未启用该功能"},
            )
        return await call_next(request)
