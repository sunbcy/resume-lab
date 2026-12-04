"""API 路由"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from . import (
    ai_service, auth, billing, config, payment, pricing, providers, quota, redeem, services, sync,
)

router = APIRouter()

# 建表（SQLite 文件位于 backend/data/，已加入 .gitignore）
# 免费版不创建兑换码/订单/支付/退款库，从磁盘上也没有付费痕迹
quota.init_db()
auth.init_db()
sync.init_db()
if not config.FREE_MODE:
    redeem.init_db()
    billing.init_db()
    payment.init_db()


class ResumeResponse(BaseModel):
    config: Dict[str, Any]
    raw: Dict[str, Any]


class SendCodeRequest(BaseModel):
    email: str


class VerifyCodeRequest(BaseModel):
    email: str
    code: str


class LoginResponse(BaseModel):
    token: str
    subject: str
    email: str
    expiresIn: int


class SessionResponse(BaseModel):
    loggedIn: bool
    email: str = ""
    subject: str = ""
    expiresAt: int = 0
    authEnabled: bool = True


class RedeemRequest(BaseModel):
    code: str


class GenerateCodesRequest(BaseModel):
    count: int = 1
    seconds: int = 86400
    usageLimit: int = 50
    maxUses: int = 1
    validDays: int = 30
    note: str = ""


class TestMailRequest(BaseModel):
    to: str


class GithubCallbackRequest(BaseModel):
    code: str
    state: str


class SyncUploadRequest(BaseModel):
    kind: str = Field(..., description="config / versions / aiRecords")
    payload: Any = Field(..., description="同步的 JSON 数据")
    updatedAt: Optional[int] = Field(None, description="本地快照时间戳，用于冲突检测")


class CreateOrderRequest(BaseModel):
    planId: str = Field(..., description="档位 ID：pass_24h / pro_monthly / max_monthly")


class PayOrderRequest(BaseModel):
    orderNo: str
    txnId: str = Field("", description="支付渠道流水号（幂等键）")


class InvoiceRequest(BaseModel):
    orderNo: str
    title: str
    taxNo: str = ""
    email: str


class AiReviewRequest(BaseModel):
    """AI 分析请求体"""

    config: Dict[str, Any] = Field(default_factory=dict, description="当前简历配置")
    jd: str = Field("", max_length=20000, description="招聘 JD 原文")
    goal: str = Field("", max_length=200, description="目标岗位 / 个人诉求")
    industry: str = Field("", max_length=100, description="行业，如 游戏 / 互联网")
    city: str = Field("", max_length=100, description="城市")
    window: str = Field("近6个月", max_length=50, description="行业信息时间窗")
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


def _bearer_token(authorization: str) -> str:
    """从 Authorization 头提取 Bearer token（兼容直接传裸 token）"""
    value = (authorization or "").strip()
    return value[7:].strip() if value.lower().startswith("bearer ") else value


def _session(authorization: str) -> Optional[Dict[str, Any]]:
    """从 Bearer token 解析登录态；无效 token 视为未登录（不报错，保持匿名可用）"""
    return auth.resolve_token(_bearer_token(authorization))


def _subject(request: Request, device_id: str, authorization: str) -> str:
    """登录用户用 email:<地址> 作为配额身份；未登录回退 device / IP+UA 摘要"""
    session = _session(authorization)
    if session:
        return session["subject"]
    host = request.client.host if request.client else ""
    ua = request.headers.get("user-agent", "")
    return quota.normalize_subject(device_id, f"{host}|{ua}")


@router.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


# ==================== P1 邮箱登录 ====================
@router.get("/auth/config", tags=["Auth"])
async def auth_config() -> Dict[str, Any]:
    """登录是否可用及发送方式（不暴露任何敏感信息）"""
    return {
        "enabled": config.AUTH_ENABLED,
        "mode": "smtp" if config.SMTP_HOST else "dev",
        "githubEnabled": auth.github_configured(),
        "codeLength": auth.CODE_LENGTH,
    }


@router.get("/auth/github/start", tags=["Auth"])
async def github_start() -> Dict[str, Any]:
    """返回 GitHub 授权跳转 URL（前端 window.location.href 过去）"""
    try:
        return {"url": auth.github_authorize_url()}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.get("/auth/github/callback", tags=["Auth"])
async def github_get_callback(
    code: str = Query("", description="GitHub 回调 code"),
    state: str = Query("", description="OAuth state"),
    error: str = Query("", description="用户拒绝授权时的错误"),
):
    """GitHub 授权回调：code 换会话后 302 回前端，token 走 URL fragment"""
    if error or not code or not state:
        return _redirect_with_auth(error="GitHub 授权已取消或未返回 code")
    try:
        result = await auth.github_exchange(code, state)
    except ValueError as exc:
        return _redirect_with_auth(error=str(exc))
    except RuntimeError as exc:
        return _redirect_with_auth(error=str(exc))
    return _redirect_with_auth(token=result["token"])


@router.post("/auth/github/exchange", tags=["Auth"])
async def github_exchange_post(req: GithubCallbackRequest) -> LoginResponse:
    """SPA 友好：前端拿到 code/state 后走此接口换 token（附 JSON 响应）"""
    try:
        return LoginResponse(**await auth.github_exchange(req.code, req.state))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


def _redirect_with_auth(token: str = "", error: str = ""):
    """把 token/error 以 fragment 形式拼到前端 URL，避免进入服务端访问日志"""
    from urllib.parse import quote

    fragment = f"auth_token={quote(token)}" if token else f"auth_error={quote(error)}"
    return RedirectResponse(url=f"{config.FRONTEND_URL}/#{fragment}", status_code=302)


@router.post("/auth/send-code", tags=["Auth"])
async def send_code(req: SendCodeRequest) -> Dict[str, Any]:
    """发送邮箱验证码。未配 SMTP 时为 dev 模式，验证码写入后端日志。"""
    try:
        return auth.send_code(req.email)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        status = 503 if "未启用" in str(exc) else 502
        raise HTTPException(status_code=status, detail=str(exc))


@router.post("/auth/verify-code", response_model=LoginResponse, tags=["Auth"])
async def verify_code(req: VerifyCodeRequest) -> LoginResponse:
    """校验验证码并登录，返回 token（前端后续通过 Bearer 携带）"""
    try:
        return LoginResponse(**auth.verify_code(req.email, req.code))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.get("/auth/me", response_model=SessionResponse, tags=["Auth"])
async def auth_me(authorization: str = Header("", alias="Authorization")) -> SessionResponse:
    """查询当前登录态（token 无效返回 loggedIn=false，不报错）"""
    session = _session(authorization)
    if not session:
        return SessionResponse(loggedIn=False, authEnabled=config.AUTH_ENABLED)
    return SessionResponse(
        loggedIn=True,
        email=session["email"],
        subject=session["subject"],
        expiresAt=session["expiresAt"],
        authEnabled=config.AUTH_ENABLED,
    )


@router.post("/auth/logout", tags=["Auth"])
async def auth_logout(authorization: str = Header("", alias="Authorization")) -> Dict[str, bool]:
    auth.revoke_token(_bearer_token(authorization))
    return {"ok": True}


# ==================== P1 兑换码核销 ====================
@router.post("/redeem", tags=["Redeem"])
async def redeem_code(
    req: RedeemRequest,
    authorization: str = Header("", alias="Authorization"),
) -> Dict[str, Any]:
    """核销兑换码开通 24h 通行证（需登录；同一账号重复兑换同一码幂等）"""
    session = _session(authorization)
    if not session:
        raise HTTPException(status_code=401, detail="请先登录后再兑换")
    try:
        return redeem.redeem(req.code, session["subject"])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.get("/redeem/info", tags=["Redeem"])
async def redeem_info(code: str = Query(..., description="兑换码")) -> Dict[str, Any]:
    """查询兑换码状态（不消耗）"""
    try:
        return redeem.code_info(code)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ==================== P2 云端同步 ====================
def _require_subject(authorization: str) -> str:
    session = _session(authorization)
    if not session:
        raise HTTPException(status_code=401, detail="请先登录后再同步")
    return session["subject"]


@router.post("/sync/upload", tags=["Sync"])
async def sync_upload(
    req: SyncUploadRequest,
    authorization: str = Header("", alias="Authorization"),
) -> Dict[str, Any]:
    """上传本地快照到云端（需登录）"""
    subject = _require_subject(authorization)
    try:
        return sync.upload(subject, req.kind, req.payload, req.updatedAt)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/sync/download", tags=["Sync"])
async def sync_download(
    authorization: str = Header("", alias="Authorization"),
    kind: str = Query("", description="config / versions / aiRecords，留空取全部"),
) -> Dict[str, Any]:
    """拉取云端快照（需登录）"""
    subject = _require_subject(authorization)
    try:
        return sync.download(subject, kind or None)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ==================== P3 多档位 / 月订阅 / 订单 / 发票 ====================
@router.get("/plans", tags=["Billing"])
async def list_plans() -> Dict[str, Any]:
    """公开档位列表（价格/权益，供前端展示；不含成本等敏感信息）"""
    return {"plans": billing.public_plans()}


@router.get("/billing/subscription", tags=["Billing"])
async def get_subscription(authorization: str = Header("", alias="Authorization")) -> Dict[str, Any]:
    """当前登录用户的订阅状态（未登录返回免费档）"""
    session = _session(authorization)
    if not session:
        return {"active": False, "planId": "free", "loginRequired": True}
    return billing.my_subscription(session["subject"])


@router.post("/billing/orders", tags=["Billing"])
async def create_order(
    req: CreateOrderRequest,
    authorization: str = Header("", alias="Authorization"),
) -> Dict[str, Any]:
    """创建订单（需登录）。真实支付未接入，支付由管理接口/模拟回调触发。"""
    session = _session(authorization)
    if not session:
        raise HTTPException(status_code=401, detail="请先登录")
    try:
        order = billing.create_order(session["subject"], req.planId)
        checkout = await payment.provider().create_checkout(order)
        return {**order, "checkoutUrl": checkout.get("checkoutUrl", ""),
                "providerOrderId": checkout.get("providerOrderId", ""),
                "paymentProvider": payment.provider_name()}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.get("/billing/orders", tags=["Billing"])
async def list_orders(authorization: str = Header("", alias="Authorization")) -> Dict[str, Any]:
    session = _session(authorization)
    if not session:
        raise HTTPException(status_code=401, detail="请先登录")
    return {"orders": billing.my_orders(session["subject"])}


@router.post("/billing/orders/pay", tags=["Billing"])
async def pay_order(
    req: PayOrderRequest,
    authorization: str = Header("", alias="Authorization"),
) -> Dict[str, Any]:
    """模拟支付回调（需登录且订单属于本人）。幂等：重复调用只发放一次权益。"""
    session = _session(authorization)
    if not session:
        raise HTTPException(status_code=401, detail="请先登录")
    try:
        return billing.mark_paid(req.orderNo, req.txnId)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/billing/payment-config", tags=["Billing"])
async def billing_payment_config() -> Dict[str, Any]:
    """前端据此决定支付按钮行为：mock 可本地确认，paddle 跳 checkout"""
    return {"provider": payment.provider_name()}


@router.post("/payments/webhook", tags=["Billing"])
async def payment_webhook(request: Request) -> Dict[str, Any]:
    """支付渠道回调：验签 -> 事件级幂等 -> 发放权益/退款（无需登录）"""
    raw = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    try:
        return await payment.handle_webhook(raw, headers)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.post("/billing/invoices", tags=["Billing"])
async def create_invoice(
    req: InvoiceRequest,
    authorization: str = Header("", alias="Authorization"),
) -> Dict[str, Any]:
    """申请发票（需登录，订单须已支付且未申请过）"""
    session = _session(authorization)
    if not session:
        raise HTTPException(status_code=401, detail="请先登录")
    try:
        return billing.request_invoice(
            session["subject"], req.orderNo, req.title, req.taxNo, req.email
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/billing/invoices", tags=["Billing"])
async def list_invoices(authorization: str = Header("", alias="Authorization")) -> Dict[str, Any]:
    session = _session(authorization)
    if not session:
        raise HTTPException(status_code=401, detail="请先登录")
    return {"invoices": billing.my_invoices(session["subject"])}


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
    authorization: str = Header("", alias="Authorization"),
) -> Dict[str, Any]:
    """查询当前身份的剩余额度（不消耗次数）。本地 fallback 模式返回不限次占位。"""
    subject = _subject(request, x_device_id, authorization)
    # 公网免费版配了限次时，无论本地/云端模型都走真实计数
    if config.FREE_MODE and config.FREE_MODE_LIMIT:
        return quota.get_quota(subject)
    if config.FREE_MODE or not providers.cloud_ready():
        return {
            "tier": "local",
            "freeLimit": 0,
            "freeUsed": 0,
            "freeRemaining": -1,
            "unlimited": True,
            "note": "免费版模式：不限制次数"
            if config.FREE_MODE
            else "本地开发模式（未配置云端模型）：不限制次数，仅供自用验证",
        }
    return quota.get_quota(subject)


@router.post("/ai/review", response_model=AiReviewResponse, tags=["AI"])
async def ai_review(
    req: AiReviewRequest,
    request: Request,
    x_device_id: str = Header("", alias="X-Device-Id"),
    authorization: str = Header("", alias="Authorization"),
) -> AiReviewResponse:
    """分析简历：额度预扣 -> 按档位选模型 -> 成功记账 / 失败退还"""
    subject = _subject(request, x_device_id, authorization)
    cloud = providers.cloud_ready()
    # 公网免费版即使只有本地 Ollama，也要按 FREE_MODE_LIMIT 真实计数
    metered = cloud or (config.FREE_MODE and config.FREE_MODE_LIMIT > 0)

    consumed: Dict[str, Any] = {"allowed": True, "tier": "free"}
    if metered:
        consumed = quota.consume(subject)
        if not consumed.get("allowed"):
            reason = consumed.get("reason", "quota_exhausted")
            messages = {
                "rate_limited": "操作太频繁，请 %s 秒后再试"
                % consumed.get("retryAfter", quota.MIN_INTERVAL_SECONDS),
                "free_exhausted": (
                    "24 小时内 %d 次免费额度已用完，请稍后再试" % config.FREE_MODE_LIMIT
                    if config.FREE_MODE
                    else "24 小时内 3 次免费额度已用完，开通 24 小时通行证后可继续使用"
                ),
                "pass_exhausted": "通行证次数已用完，请重新开通",
            }
            raise HTTPException(
                status_code=429,
                detail=messages.get(reason, "额度不足，请稍后再试"),
            )

    if not config.AI_API_KEY and not cloud:
        if metered:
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
        if metered:
            quota.refund(consumed)
        raise
    except Exception as exc:  # noqa: BLE001
        if metered:
            quota.refund(consumed)
            cost = pricing.calculate(profile.model, usage)
            quota.record_usage(
                subject, consumed["tier"], profile.name, profile.model, usage, False,
                str(exc), cost["costUsd"],
            )
        raise HTTPException(status_code=502, detail=f"AI 分析失败: {exc}")

    if metered:
        cost = pricing.calculate(profile.model, usage)
        quota.record_usage(
            subject, consumed["tier"], profile.name, profile.model, usage, True,
            cost_usd=cost["costUsd"],
        )
        data["quota"] = quota.get_quota(subject)
    else:
        data["quota"] = {
            "tier": "local",
            "unlimited": True,
            "note": "免费版模式：不限制次数"
            if config.FREE_MODE
            else "本地开发模式（未配置云端模型）：不限制次数",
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


@router.post("/admin/codes", tags=["Admin"])
async def create_codes(
    req: GenerateCodesRequest,
    x_admin_token: str = Header("", alias="X-Admin-Token"),
) -> Dict[str, Any]:
    """批量生成兑换码（需管理令牌）"""
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="未配置或无效的管理令牌")
    codes = redeem.generate_codes(
        req.count, req.seconds, req.usageLimit, req.maxUses, req.validDays, req.note
    )
    return {"count": len(codes), "codes": codes}


@router.post("/admin/test-mail", tags=["Admin"])
async def test_mail(
    req: TestMailRequest,
    x_admin_token: str = Header("", alias="X-Admin-Token"),
) -> Dict[str, Any]:
    """SMTP 自检：发一封测试邮件，用于验证发信配置是否正确"""
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="未配置或无效的管理令牌")
    try:
        auth.normalize_email(req.to)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    try:
        mode = auth.send_mail(req.to, "Resume Lab SMTP 测试", "如果你收到这封邮件，SMTP 配置成功。")
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return {"ok": True, "mode": mode, "to": req.to}


@router.get("/admin/usage", tags=["Admin"])
async def admin_usage(
    x_admin_token: str = Header("", alias="X-Admin-Token"),
    days: int = Query(30, description="统计最近多少天"),
):
    """成本 / token 用量统计（需管理令牌）"""
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="未配置或无效的管理令牌")
    return quota.usage_summary(days)


@router.get("/admin/dashboard", tags=["Admin"])
async def admin_dashboard(
    x_admin_token: str = Header("", alias="X-Admin-Token"),
    days: int = Query(30, description="统计最近多少天"),
):
    """运营看板：成本/调用 + 订单收入 + 活跃用户 + 订阅分布 + 趋势"""
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="未配置或无效的管理令牌")
    return billing.dashboard(days)


@router.post("/admin/orders/pay", tags=["Admin"])
async def admin_pay_order(
    req: PayOrderRequest,
    x_admin_token: str = Header("", alias="X-Admin-Token"),
) -> Dict[str, Any]:
    """管理侧支付确认（真实支付渠道接入后由回调调用；当前用于内测）"""
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="未配置或无效的管理令牌")
    try:
        return billing.mark_paid(req.orderNo, req.txnId)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


class RefundRequest(BaseModel):
    orderNo: str
    amountCny: float = Field(0, ge=0, description="0 = 全额退款")
    reason: str = ""


@router.post("/admin/orders/refund", tags=["Admin"])
async def admin_refund_order(
    req: RefundRequest,
    x_admin_token: str = Header("", alias="X-Admin-Token"),
) -> Dict[str, Any]:
    """管理员退款：调渠道退款 API -> 标记订单 -> 撤销权益"""
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="未配置或无效的管理令牌")
    try:
        return await payment.refund_order(req.orderNo, req.amountCny, req.reason)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.get("/admin/refunds", tags=["Admin"])
async def admin_list_refunds(
    x_admin_token: str = Header("", alias="X-Admin-Token"),
) -> Dict[str, Any]:
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="未配置或无效的管理令牌")
    return {"refunds": payment.list_refunds()}


@router.get("/admin/invoices", tags=["Admin"])
async def admin_list_invoices(
    x_admin_token: str = Header("", alias="X-Admin-Token"),
    status: str = Query("", description="按状态筛选"),
) -> Dict[str, Any]:
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="未配置或无效的管理令牌")
    return {"invoices": billing.list_invoices(status)}


@router.post("/admin/invoices/status", tags=["Admin"])
async def admin_invoice_status(
    invoice_no: str = Query(..., description="发票号"),
    status: str = Query("issued", description="issued / rejected"),
    x_admin_token: str = Header("", alias="X-Admin-Token"),
) -> Dict[str, Any]:
    """标记发票已开具 / 驳回"""
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="未配置或无效的管理令牌")
    try:
        return billing.mark_invoice_issued(invoice_no, status)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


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
