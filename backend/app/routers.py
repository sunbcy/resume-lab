"""API 路由"""

from typing import Any, Dict, List

from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field

from . import ai_service, config, providers, quota, services

router = APIRouter()

# 建表（SQLite 文件位于 backend/data/，已加入 .gitignore）
quota.init_db()


class ResumeResponse(BaseModel):
    config: Dict[str, Any]
    raw: Dict[str, Any]


class AiReviewRequest(BaseModel):
    """AI 分析请求体"""

    config: Dict[str, Any] = Field(default_factory=dict, description="当前简历配置")
    jd: str = Field("", description="招聘 JD 原文")
    goal: str = Field("", description="目标岗位 / 个人诉求")
    industry: str = Field("", description="行业，如 游戏 / 互联网")
    city: str = Field("", description="城市")
    window: str = Field("近6个月", description="行业信息时间窗")
    lang: str = Field("zh_CN", description="输出语言")
    sections: List[str] = Field(
        default_factory=lambda: ["polish", "glossary", "plan"],
        description="需要的分析能力",
    )


class AiReviewResponse(BaseModel):
    summary: str = ""
    sources: List[Dict[str, str]] = Field(default_factory=list)
    industryNotes: List[str] = Field(default_factory=list)
    issues: List[Dict[str, Any]] = Field(default_factory=list)
    rewrites: List[Dict[str, str]] = Field(default_factory=list)
    glossary: List[Dict[str, str]] = Field(default_factory=list)
    plan: Dict[str, Any] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)
    # 解析失败时保留的模型原始输出（正常为空）
    rawText: str = ""
    # 本次调用后的额度快照（本地 fallback 模式为不限次占位）
    quota: Dict[str, Any] = Field(default_factory=dict)
    tier: str = "free"


def _subject(request: Request, device_id: str) -> str:
    """P0 匿名身份；P1 登录后改为从 session 取 email/phone/wx 身份"""
    host = request.client.host if request.client else ""
    ua = request.headers.get("user-agent", "")
    return quota.normalize_subject(device_id, f"{host}|{ua}")


@router.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@router.get("/ai/status", tags=["AI"])
async def ai_status() -> Dict[str, Any]:
    """前端据此提示是否已配置 AI（不暴露 key）与当前模型档位"""
    search = config.SEARCH_PROVIDER
    if search == "auto":
        search = "tavily" if config.TAVILY_API_KEY else "none"
    return {
        "configured": bool(config.AI_API_KEY) or providers.cloud_ready(),
        "model": config.AI_MODEL,
        "baseUrl": config.AI_BASE_URL,
        "noThink": config.AI_NO_THINK,
        "jsonMode": config.AI_JSON_MODE,
        "search": search,
        "searchConfigured": search == "ddg"
        or (search == "tavily" and bool(config.TAVILY_API_KEY)),
        **providers.status(),
    }


@router.get("/ai/quota", tags=["AI"])
async def ai_quota(
    request: Request,
    x_device_id: str = Header("", alias="X-Device-Id"),
) -> Dict[str, Any]:
    """查询当前身份的剩余额度（不消耗次数）。本地 fallback 模式返回不限次占位。"""
    subject = _subject(request, x_device_id)
    if not providers.cloud_ready():
        return {
            "tier": "local",
            "freeLimit": 0,
            "freeUsed": 0,
            "freeRemaining": -1,
            "unlimited": True,
            "note": "本地开发模式（未配置云端模型）：不限制次数，仅供自用验证",
        }
    return quota.get_quota(subject)


@router.post("/ai/review", response_model=AiReviewResponse, tags=["AI"])
async def ai_review(
    req: AiReviewRequest,
    request: Request,
    x_device_id: str = Header("", alias="X-Device-Id"),
) -> AiReviewResponse:
    """分析简历：额度预扣 -> 按档位选模型 -> 成功记账 / 失败退还"""
    subject = _subject(request, x_device_id)
    cloud = providers.cloud_ready()

    # 云端模式才真实限次；本地 fallback（未配置云端 key）不限制，仅供自用
    consumed: Dict[str, Any] = {"allowed": True, "tier": "free"}
    if cloud:
        consumed = quota.consume(subject)
        if not consumed.get("allowed"):
            reason = consumed.get("reason", "quota_exhausted")
            messages = {
                "rate_limited": "操作太频繁，请 %s 秒后再试"
                % consumed.get("retryAfter", quota.MIN_INTERVAL_SECONDS),
                "free_exhausted": "24 小时内 3 次免费额度已用完，开通 24 小时通行证后可继续使用",
                "pass_exhausted": "通行证次数已用完，请重新开通",
            }
            raise HTTPException(
                status_code=429,
                detail=messages.get(reason, "额度不足，请稍后再试"),
            )

    if not config.AI_API_KEY and not cloud:
        if cloud:
            quota.refund(consumed)
        raise HTTPException(
            status_code=503,
            detail="未配置任何可用模型：请在 backend/.env 设置 AI_API_KEY（本地 Ollama）或 DEEPSEEK_API_KEY（云端）。",
        )

    profile = providers.get_profile(consumed["tier"])
    usage: Dict[str, Any] = {}
    try:
        data = await ai_service.analyze(req.model_dump(), profile, usage)
    except HTTPException:
        if cloud:
            quota.refund(consumed)
        raise
    except Exception as exc:  # noqa: BLE001
        if cloud:
            quota.refund(consumed)
            quota.record_usage(
                subject, consumed["tier"], profile.name, profile.model, usage, False, str(exc)
            )
        raise HTTPException(status_code=502, detail=f"AI 分析失败: {exc}")

    if cloud:
        quota.record_usage(
            subject, consumed["tier"], profile.name, profile.model, usage, True
        )
        data["quota"] = quota.get_quota(subject)
    else:
        data["quota"] = {
            "tier": "local",
            "unlimited": True,
            "note": "本地开发模式（未配置云端模型）：不限制次数",
        }
    data["tier"] = consumed["tier"]
    return AiReviewResponse(**data)


@router.post("/admin/grant-pass", tags=["Admin"])
async def grant_pass(
    request: Request,
    x_admin_token: str = Header("", alias="X-Admin-Token"),
    subject: str = Query(..., description="身份标识，如 device:xxxx 或 email:bob@x.com"),
    seconds: int = Query(86400),
    limit: int = Query(50),
):
    """发放 / 续期 24h 通行证（P1 支付回调 / 兑换码核销调用；P0 用此管理接口验证）"""
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="未配置或无效的管理令牌")
    return quota.grant_pass(quota.normalize_subject(subject), seconds, limit)


@router.get("/resume", response_model=ResumeResponse)
async def get_resume(
    user: str = Query(..., description="GitHub 用户名"),
    branch: str = Query("master", description="分支名"),
    lang: str = Query("zh_CN", description="语言：zh_CN / en_US"),
) -> ResumeResponse:
    """拉取用户仓库中的 resume.json，并按语言合并后返回"""
    try:
        data = await services.get_resume(user, branch, lang)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=404, detail=f"无法获取简历数据: {exc}")
    return ResumeResponse(**data)


@router.get("/resume/default", response_model=ResumeResponse)
async def get_default_resume(
    lang: str = Query("zh_CN", description="语言：zh_CN / en_US"),
) -> ResumeResponse:
    """内置默认模板数据"""
    return ResumeResponse(**await services.get_default_resume(lang))


@router.post("/cache/clear")
async def clear_cache() -> Dict[str, str]:
    services.clear_cache()
    return {"status": "cache cleared"}
