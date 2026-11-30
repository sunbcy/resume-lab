"""FastAPI 应用入口"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config, security
from .routers import router

app = FastAPI(
    title="Resume Generator API",
    version="1.0.0",
    description="在线简历生成器后端：GitHub resume.json 代理 + 缓存 + 国际化合并",
)

# P2 公共安全：Host 白名单 -> 请求体上限 -> 限流 -> CORS
# 注意 Starlette 中间件按「后加先执行」顺序生效
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Device-Id", "X-Admin-Token"],
)
app.add_middleware(security.RateLimitMiddleware)
app.add_middleware(security.BodySizeLimitMiddleware)
if config.ALLOWED_HOSTS:
    app.add_middleware(security.HostGuardMiddleware)

app.include_router(router, prefix="/api")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
