"""真实支付渠道接入（可插拔 provider）：创建支付会话 / webhook 验签与事件级幂等 / 退款。

设计目标：
  - provider 可换（mock / paddle），业务层只依赖统一接口；
  - webhook 验签失败一律 400，不进入业务；
  - 事件级幂等：payment_events.event_id 唯一，同一事件重复投递只处理一次；
  - 订单级幂等：复用 billing.mark_paid 的 orders.status='paid' 判定；
  - 退款：调渠道退款 API 成功后写 refunds 表，并撤销对应权益（quota）。

无新增 pip 依赖：HMAC 用标准库 hmac/hashlib，HTTP 用 httpx。
"""

import hashlib
import hmac
import json
import sqlite3
import time
import uuid
from abc import ABC, abstractmethod
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, Optional
from urllib.parse import urlencode

import httpx

from . import billing, config, quota

_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "payment.db"
WEBHOOK_TOLERANCE = 5 * 60  # 签名时间戳容差 5 分钟


def _connect() -> sqlite3.Connection:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def _tx() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def _read() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    with _tx() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS payment_events (
                event_id   TEXT PRIMARY KEY,
                provider   TEXT NOT NULL,
                event_type TEXT NOT NULL,
                order_no   TEXT NOT NULL DEFAULT '',
                payload    TEXT NOT NULL,
                received_at INTEGER NOT NULL,
                result     TEXT NOT NULL DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_pay_events_order ON payment_events(order_no);

            CREATE TABLE IF NOT EXISTS refunds (
                refund_id  TEXT PRIMARY KEY,
                order_no   TEXT NOT NULL,
                amount_cny REAL NOT NULL,
                reason     TEXT NOT NULL DEFAULT '',
                provider   TEXT NOT NULL,
                status     TEXT NOT NULL DEFAULT 'pending',
                created_at INTEGER NOT NULL,
                finished_at INTEGER
            );
            CREATE INDEX IF NOT EXISTS idx_refunds_order ON refunds(order_no);
            """
        )


# ==================== Provider 抽象 ====================
class PaymentProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def create_checkout(self, order: Dict[str, Any]) -> Dict[str, Any]:
        """返回 {checkoutUrl, providerOrderId}"""
        raise NotImplementedError

    def verify_signature(self, raw_body: bytes, headers: Dict[str, str]) -> bool:
        """验签；默认不验（仅 mock 使用）"""
        return True

    @abstractmethod
    async def refund(self, order: Dict[str, Any], amount_cny: float, reason: str) -> Dict[str, Any]:
        """退款，返回 {refundId, status}"""
        raise NotImplementedError


class MockProvider(PaymentProvider):
    """本地模拟：checkout 指向前端确认页；webhook 用共享密钥 HMAC（可选）。"""

    name = "mock"

    async def create_checkout(self, order: Dict[str, Any]) -> Dict[str, Any]:
        query = urlencode({"order_no": order["orderNo"], "amount": order["amountCny"]})
        return {
            "checkoutUrl": f"{config.FRONTEND_URL}/?{query}#payment_mock",
            "providerOrderId": f"mock-{order['orderNo']}",
        }

    def verify_signature(self, raw_body: bytes, headers: Dict[str, str]) -> bool:
        secret = config.PADDLE_WEBHOOK_SECRET
        if not secret:
            return True  # 本地 mock 无密钥时放行，便于自测
        sig = headers.get("x-mock-signature", "")
        expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, expected)

    async def refund(self, order: Dict[str, Any], amount_cny: float, reason: str) -> Dict[str, Any]:
        return {"refundId": f"mockrefund-{uuid.uuid4().hex[:10]}", "status": "succeeded"}


class PaddleProvider(PaymentProvider):
    """Paddle Billing（个人开发者友好，支持支付宝/微信）。

    注意：Paddle Billing 的 product/price 需预先在后台创建并与 plan 对应。
    这里通过 custom_data 回传 order_no，webhook 事件里取回。
    """

    name = "paddle"

    def _base(self) -> str:
        return (
            "https://sandbox-api.paddle.com"
            if config.PADDLE_SANDBOX
            else "https://api.paddle.com"
        )

    async def create_checkout(self, order: Dict[str, Any]) -> Dict[str, Any]:
        if not config.PADDLE_API_KEY:
            raise RuntimeError("未配置 PADDLE_API_KEY")
        price_id = billing.get_plan(order["planId"]).get("paddlePriceId", "")
        if not price_id:
            raise RuntimeError("该档位未配置 paddlePriceId，请在 PLANS_JSON 中补充")
        body = {
            "data": {
                "items": [{"price_id": price_id, "quantity": 1}],
                "customer_email": order.get("email", ""),
                "custom_data": {"order_no": order["orderNo"]},
                "success_url": f"{config.PAYMENT_RETURN_URL}/?order_no={order['orderNo']}#payment_success",
            }
        }
        headers = {
            "Authorization": f"Bearer {config.PADDLE_API_KEY}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=20, trust_env=True) as client:
            resp = await client.post(f"{self._base()}/transactions", json=body, headers=headers)
        if resp.status_code >= 400:
            raise RuntimeError(f"Paddle 创建交易失败（{resp.status_code}）：{resp.text[:200]}")
        data = resp.json().get("data", {})
        checkout = data.get("checkout", {}) or {}
        return {
            "checkoutUrl": checkout.get("url", ""),
            "providerOrderId": data.get("id", ""),
        }

    def verify_signature(self, raw_body: bytes, headers: Dict[str, str]) -> bool:
        """Paddle webhook 签名：Paddle-Signature: ts=...;h1=..."""
        secret = config.PADDLE_WEBHOOK_SECRET
        if not secret:
            raise RuntimeError("未配置 PADDLE_WEBHOOK_SECRET，拒绝 webhook")
        raw_sig = headers.get("paddle-signature", "")
        try:
            parts = dict(p.split("=", 1) for p in raw_sig.split(";") if "=" in p)
            ts, sig = int(parts["ts"]), parts["h1"]
        except Exception:
            return False
        if abs(int(time.time()) - ts) > WEBHOOK_TOLERANCE:
            return False
        signed = f"{ts}:".encode() + raw_body
        expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, expected)

    async def refund(self, order: Dict[str, Any], amount_cny: float, reason: str) -> Dict[str, Any]:
        if not config.PADDLE_API_KEY:
            raise RuntimeError("未配置 PADDLE_API_KEY")
        txn_id = order.get("txnId", "")
        if not txn_id:
            raise RuntimeError("订单缺少渠道交易号，无法退款")
        body = {
            "transaction_id": txn_id,
            "reason": reason or "用户申请退款",
        }
        headers = {
            "Authorization": f"Bearer {config.PADDLE_API_KEY}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=20, trust_env=True) as client:
            resp = await client.post(f"{self._base()}/refunds", json=body, headers=headers)
        if resp.status_code >= 400:
            raise RuntimeError(f"Paddle 退款失败（{resp.status_code}）：{resp.text[:200]}")
        data = resp.json().get("data", {})
        return {"refundId": data.get("id", ""), "status": data.get("status", "pending")}


def provider() -> PaymentProvider:
    if config.PAYMENT_PROVIDER == "paddle":
        return PaddleProvider()
    return MockProvider()


def provider_name() -> str:
    return provider().name


# ==================== 事件幂等 ====================
def record_event(
    event_id: str, event_type: str, order_no: str, payload: Dict[str, Any], result: str = ""
) -> bool:
    """写入事件表。返回 True=首次，False=重复（幂等跳过）"""
    if not event_id:
        raise ValueError("事件缺少 event_id")
    with _tx() as conn:
        exists = conn.execute(
            "SELECT 1 FROM payment_events WHERE event_id=?", (event_id,)
        ).fetchone()
        if exists:
            return False
        conn.execute(
            "INSERT INTO payment_events(event_id, provider, event_type, order_no, payload, "
            "received_at, result) VALUES(?,?,?,?,?,?,?)",
            (
                event_id, provider_name(), event_type, order_no,
                json.dumps(payload, ensure_ascii=False)[:20000], int(time.time()), result,
            ),
        )
    return True


def event_status(event_id: str) -> Optional[Dict[str, Any]]:
    with _read() as conn:
        row = conn.execute(
            "SELECT event_id, provider, event_type, order_no, received_at, result "
            "FROM payment_events WHERE event_id=?", (event_id,)
        ).fetchone()
    return dict(row) if row else None


async def handle_webhook(raw_body: bytes, headers: Dict[str, str]) -> Dict[str, Any]:
    """验签 -> 事件幂等 -> 按事件类型处理（支付成功/退款）"""
    prov = provider()
    if not prov.verify_signature(raw_body, headers):
        raise ValueError("webhook 验签失败")
    try:
        event = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"webhook 不是合法 JSON：{exc}")

    event_id = str(event.get("event_id") or event.get("id") or "")
    event_type = str(event.get("event_type") or event.get("type") or "")
    data = event.get("data", {}) or {}
    if isinstance(data, dict):
        custom = data.get("custom_data", {}) or {}
        order_no = str(custom.get("order_no") or data.get("order_no") or "")
        txn_id = str(data.get("id") or "")
        paid = bool(data.get("paid") or event_type.endswith("completed") or event_type == "transaction.completed")
        refunded = event_type.endswith("refunded") or event_type == "transaction.refunded"
    else:
        order_no, txn_id, paid, refunded = "", "", False, False

    if not record_event(event_id, event_type, order_no, event):
        return {"duplicate": True, "eventId": event_id}

    result = "ignored"
    if paid and order_no:
        paid_result = billing.mark_paid(order_no, txn_id)
        result = "already_paid" if paid_result.get("alreadyPaid") else "paid"
    elif refunded and order_no:
        # 渠道主动退款：走统一退款处理（不再重复向渠道发起）
        refund_result = await refund_order(order_no, 0, "渠道退款事件", skip_provider=True)
        result = f"refunded:{refund_result['status']}"

    with _tx() as conn:
        conn.execute(
            "UPDATE payment_events SET result=? WHERE event_id=?", (result, event_id)
        )
    return {"duplicate": False, "eventId": event_id, "result": result, "orderNo": order_no}


# ==================== 退款 ====================
async def refund_order(order_no: str, amount_cny: float, reason: str = "", skip_provider: bool = False) -> Dict[str, Any]:
    """退款：调渠道退款（可跳过，用于渠道主动退款事件）-> 标记订单 -> 撤销权益"""
    # 订单在 billing.db，跨库只通过 billing 模块读取
    order_data = billing.get_order(order_no)
    if order_data["status"] != "paid":
        raise ValueError("仅已支付订单可退款")

    with _tx() as conn:
        dup = conn.execute(
            "SELECT 1 FROM refunds WHERE order_no=? AND status IN ('pending','succeeded')",
            (order_no,),
        ).fetchone()
        if dup:
            raise ValueError("该订单已有退款记录")
        refund_id = f"RF{int(time.time())}{uuid.uuid4().hex[:6].upper()}"
        conn.execute(
            "INSERT INTO refunds(refund_id, order_no, amount_cny, reason, provider, status, created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (refund_id, order_no, amount_cny or order_data["amount_cny"], reason[:200],
             provider_name(), "pending", int(time.time())),
        )

    if not skip_provider:
        try:
            res = await provider().refund(
                order_data, amount_cny or order_data["amount_cny"], reason
            )
        except Exception:
            with _tx() as conn:
                conn.execute(
                    "UPDATE refunds SET status='failed', finished_at=? WHERE refund_id=?",
                    (int(time.time()), refund_id),
                )
            raise
        refund_id = res.get("refundId") or refund_id
        status = "succeeded" if res.get("status") in ("succeeded", "success", "paid") else "pending"
    else:
        status = "succeeded"

    with _tx() as conn:
        conn.execute(
            "UPDATE refunds SET status=?, finished_at=?, refund_id=? WHERE order_no=? AND status='pending'",
            (status, int(time.time()), refund_id, order_no),
        )
    # 订单/订阅在 billing.db，跨库通过 billing 模块更新
    billing.mark_refunded(order_no)

    # 撤销权益（独立库，失败不影响退款记录）
    try:
        quota.revoke_by_subject_plan(order_data["subject"], order_data["plan_id"])
    except Exception as exc:  # noqa: BLE001
        print(f"[payment] 撤销权益失败（{order_no}）: {exc}", flush=True)
    return {"refundId": refund_id, "status": status, "orderNo": order_no}


def list_refunds(limit: int = 100) -> list:
    with _read() as conn:
        rows = conn.execute(
            "SELECT * FROM refunds ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]
