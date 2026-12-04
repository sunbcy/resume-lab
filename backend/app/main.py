"""FastAPI 应用入口"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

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
if config.FREE_MODE:
    app.add_middleware(security.FreeModeMiddleware)

app.include_router(router, prefix="/api")

# 部署模式：后端直接托管构建好的前端，Tunnel 只需转发 8000 一个端口。
# 本地开发保持 SERVE_FRONTEND=false，仍由 Vite 5173 提供前端。
if config.SERVE_FRONTEND:
    _dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if (_dist / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa_fallback(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not Found")
            candidate = (_dist / full_path).resolve()
            try:
                candidate.relative_to(_dist.resolve())
            except ValueError:
                raise HTTPException(status_code=404, detail="Not Found")
            if candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(_dist / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
