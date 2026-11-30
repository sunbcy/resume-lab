"""P3 多档位 / 月订阅 / 订单 / 发票 / 运营看板（SQLite，无新增依赖）。

边界：不接真实支付渠道。订单支付由管理员接口或「模拟支付回调」触发，且回调幂等
（同一 order_no 重复回调只发放一次权益）。真实支付接入时只需替换 mark_paid 的触发方。

档位放在 config.PLANS_JSON 可覆盖；内置四档：
  free        免费：24h 内 3 次，flash 模型，无实时检索
  pass_24h    24h 通行证：50 次，pro 模型 + 检索（P1 兑换码/发券对应此档）
  pro_monthly 月订阅 Pro：每月 300 次，pro 模型 + 检索
  max_monthly 月订阅 Max：每月 1500 次，max 模型 + 检索
月订阅按「自然月」重置：entitlement 到期 30 天后需续费（骨架不做自动扣款）。
"""

import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from . import config, quota

_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "billing.db"

DEFAULT_PLANS: Dict[str, Dict[str, Any]] = {
    "free": {
        "name": "免费版", "priceCny": 0, "period": "24h", "uses": quota.FREE_LIMIT,
        "model": config.AI_FREE_MODEL, "search": False, "tier": "free",
        "features": ["24 小时内 3 次分析", "基础润色 / 术语 / 学习计划"],
    },
    "pass_24h": {
        "name": "24 小时通行证", "priceCny": 9.9, "period": "24h", "uses": 50,
        "model": config.AI_PAID_MODEL, "search": True, "tier": "paid",
        "features": ["50 次分析", "Pro 模型 + 实时行业检索"],
    },
    "pro_monthly": {
        "name": "Pro 月订阅", "priceCny": 49, "period": "month", "uses": 300,
        "model": config.AI_PAID_MODEL, "search": True, "tier": "paid",
        "features": ["每月 300 次", "Pro 模型 + 实时检索", "云端同步"],
    },
    "max_monthly": {
        "name": "Max 月订阅", "priceCny": 199, "period": "month", "uses": 1500,
        "model": config.AI_PAID_MODEL, "search": True, "tier": "paid",
        "features": ["每月 1500 次", "Pro 模型 + 实时检索", "云端同步", "优先支持"],
    },
}
MONTH_SECONDS = 30 * 24 * 3600
ORDER_STATUS = ("pending", "paid", "cancelled", "refunded")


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
            CREATE TABLE IF NOT EXISTS orders (
                order_no    TEXT PRIMARY KEY,
                subject     TEXT NOT NULL,
                plan_id     TEXT NOT NULL,
                amount_cny  REAL NOT NULL,
                status      TEXT NOT NULL DEFAULT 'pending',
                created_at  INTEGER NOT NULL,
                paid_at     INTEGER,
                txn_id      TEXT NOT NULL DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_orders_subject ON orders(subject, created_at);

            CREATE TABLE IF NOT EXISTS subscriptions (
                subject      TEXT NOT NULL,
                plan_id      TEXT NOT NULL,
                started_at   INTEGER NOT NULL,
                expires_at   INTEGER NOT NULL,
                auto_renew   INTEGER NOT NULL DEFAULT 0,
                status       TEXT NOT NULL DEFAULT 'active',
                order_no     TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (subject, plan_id)
            );
            CREATE INDEX IF NOT EXISTS idx_subs_subject ON subscriptions(subject, expires_at);

            CREATE TABLE IF NOT EXISTS invoices (
                invoice_no   TEXT PRIMARY KEY,
                order_no     TEXT NOT NULL,
                subject      TEXT NOT NULL,
                title        TEXT NOT NULL,
                tax_no       TEXT NOT NULL DEFAULT '',
                email        TEXT NOT NULL,
                amount_cny   REAL NOT NULL,
                status       TEXT NOT NULL DEFAULT 'requested',
                created_at   INTEGER NOT NULL,
                issued_at    INTEGER
            );
            CREATE INDEX IF NOT EXISTS idx_invoices_subject ON invoices(subject, created_at);
            """
        )


def plans() -> Dict[str, Dict[str, Any]]:
    result = {k: dict(v) for k, v in DEFAULT_PLANS.items()}
    raw = (config.PLANS_JSON or "").strip()
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                for pid, patch in parsed.items():
                    if isinstance(patch, dict) and pid in result:
                        result[pid].update(patch)
        except Exception as exc:  # noqa: BLE001
            print(f"[billing] PLANS_JSON 解析失败，使用默认档位: {exc}", flush=True)
    return result


def public_plans() -> List[Dict[str, Any]]:
    return [
        {"id": pid, **info} for pid, info in plans().items() if pid != "free" or info["priceCny"] == 0
    ]


def get_plan(plan_id: str) -> Dict[str, Any]:
    info = plans().get(plan_id)
    if not info:
        raise ValueError(f"不存在的档位：{plan_id}")
    return info


def create_order(subject: str, plan_id: str) -> Dict[str, Any]:
    """创建订单（pending）。真实支付时由渠道回调 mark_paid；内测用管理接口。"""
    if not subject:
        raise ValueError("请先登录")
    plan = get_plan(plan_id)
    if plan["priceCny"] <= 0:
        raise ValueError("免费档无需下单")
    now = int(time.time())
    order_no = f"RL{now}{uuid.uuid4().hex[:6].upper()}"
    with _tx() as conn:
        conn.execute(
            "INSERT INTO orders(order_no, subject, plan_id, amount_cny, status, created_at) "
            "VALUES(?,?,?,?, 'pending', ?)",
            (order_no, subject, plan_id, float(plan["priceCny"]), now),
        )
    return {"orderNo": order_no, "planId": plan_id, "amountCny": plan["priceCny"], "status": "pending"}


def mark_paid(order_no: str, txn_id: str = "") -> Dict[str, Any]:
    """支付回调（幂等）：同一订单重复调用只发放一次权益。"""
    now = int(time.time())
    with _tx() as conn:
        row = conn.execute(
            "SELECT order_no, subject, plan_id, amount_cny, status FROM orders WHERE order_no=?",
            (order_no,),
        ).fetchone()
        if not row:
            raise ValueError("订单不存在")
        if row["status"] == "paid":
            return {"alreadyPaid": True, "orderNo": order_no, "subject": row["subject"]}
        if row["status"] != "pending":
            raise ValueError(f"订单状态不支持支付：{row['status']}")
        subject, plan_id = row["subject"], row["plan_id"]
        plan = plans().get(plan_id)
        if not plan:
            raise ValueError("订单档位配置不存在")
        seconds = MONTH_SECONDS if plan["period"] == "month" else 24 * 3600
        conn.execute(
            "UPDATE orders SET status='paid', paid_at=?, txn_id=? WHERE order_no=?",
            (now, txn_id[:100], order_no),
        )
        conn.execute(
            "INSERT INTO subscriptions(subject, plan_id, started_at, expires_at, order_no) "
            "VALUES(?,?,?,?,?) "
            "ON CONFLICT(subject, plan_id) DO UPDATE SET started_at=excluded.started_at, "
            "expires_at=excluded.expires_at, order_no=excluded.order_no, status='active'",
            (subject, plan_id, now, now + seconds, order_no),
        )

    # quota 是另一个 SQLite 库，无法与 billing 共享事务；在 billing 提交后单独发放。
    # 幂等由 orders.status='paid' 保证：发放失败后重试会走 alreadyPaid 分支而漏发。
    # 因此失败时把订单回退为 pending，允许安全重试。
    kind = f"sub_{plan_id}" if plan["period"] == "month" else "pass_24h"
    try:
        quota.grant_pass(subject, seconds, int(plan["uses"]), kind=kind)
    except Exception:
        with _tx() as conn:
            conn.execute(
                "UPDATE orders SET status='pending', paid_at=NULL, txn_id='' WHERE order_no=?",
                (order_no,),
            )
            conn.execute(
                "DELETE FROM subscriptions WHERE order_no=? AND subject=?", (order_no, subject)
            )
        raise RuntimeError("权益发放失败，订单已回退，请重试")
    return {"alreadyPaid": False, "orderNo": order_no, "subject": subject, "planId": plan_id}


def get_order(order_no: str) -> Dict[str, Any]:
    """读取订单详情（供 payment 模块跨库调用，只读）"""
    with _read() as conn:
        row = conn.execute(
            "SELECT order_no, subject, plan_id, amount_cny, status, paid_at, txn_id "
            "FROM orders WHERE order_no=?", (order_no,)
        ).fetchone()
    if not row:
        raise ValueError("订单不存在")
    return dict(row)


def mark_refunded(order_no: str) -> None:
    """标记订单与订阅为已退款（payment 模块跨库调用）"""
    with _tx() as conn:
        conn.execute("UPDATE orders SET status='refunded' WHERE order_no=?", (order_no,))
        conn.execute("UPDATE subscriptions SET status='refunded' WHERE order_no=?", (order_no,))


def cancel_order(order_no: str) -> Dict[str, Any]:
    with _tx() as conn:
        row = conn.execute("SELECT status FROM orders WHERE order_no=?", (order_no,)).fetchone()
        if not row:
            raise ValueError("订单不存在")
        if row["status"] != "pending":
            raise ValueError("仅待支付订单可取消")
        conn.execute("UPDATE orders SET status='cancelled' WHERE order_no=?", (order_no,))
    return {"orderNo": order_no, "status": "cancelled"}


def my_orders(subject: str) -> List[Dict[str, Any]]:
    with _read() as conn:
        rows = conn.execute(
            "SELECT order_no, plan_id, amount_cny, status, created_at, paid_at "
            "FROM orders WHERE subject=? ORDER BY created_at DESC LIMIT 50",
            (subject,),
        ).fetchall()
    return [dict(r) for r in rows]


def my_subscription(subject: str) -> Dict[str, Any]:
    now = int(time.time())
    with _read() as conn:
        row = conn.execute(
            "SELECT plan_id, started_at, expires_at, auto_renew, status, order_no "
            "FROM subscriptions WHERE subject=? AND status='active' AND expires_at>? "
            "ORDER BY expires_at DESC LIMIT 1",
            (subject, now),
        ).fetchone()
    if not row:
        return {"active": False, "planId": "free", "quota": quota.get_quota(subject)}
    return {
        "active": True,
        "planId": row["plan_id"],
        "startedAt": row["started_at"],
        "expiresAt": row["expires_at"],
        "autoRenew": bool(row["auto_renew"]),
        "orderNo": row["order_no"],
        "quota": quota.get_quota(subject),
    }


def request_invoice(subject: str, order_no: str, title: str, tax_no: str, email: str) -> Dict[str, Any]:
    """申请发票（订单须已支付；同一订单仅可申请一次）"""
    from . import auth

    email = auth.normalize_email(email)
    title = (title or "").strip()
    if not title:
        raise ValueError("发票抬头不能为空")
    now = int(time.time())
    with _tx() as conn:
        order = conn.execute(
            "SELECT subject, amount_cny, status FROM orders WHERE order_no=?", (order_no,)
        ).fetchone()
        if not order or order["subject"] != subject:
            raise ValueError("订单不存在或不属于当前账号")
        if order["status"] != "paid":
            raise ValueError("仅已支付订单可申请发票")
        exists = conn.execute(
            "SELECT 1 FROM invoices WHERE order_no=?", (order_no,)
        ).fetchone()
        if exists:
            raise ValueError("该订单已申请过发票")
        invoice_no = f"FP{now}{uuid.uuid4().hex[:5].upper()}"
        conn.execute(
            "INSERT INTO invoices(invoice_no, order_no, subject, title, tax_no, email, amount_cny, created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (invoice_no, order_no, subject, title[:100], tax_no[:50], email,
             order["amount_cny"], now),
        )
    return {"invoiceNo": invoice_no, "status": "requested"}


def my_invoices(subject: str) -> List[Dict[str, Any]]:
    with _read() as conn:
        rows = conn.execute(
            "SELECT invoice_no, order_no, title, amount_cny, status, created_at, issued_at "
            "FROM invoices WHERE subject=? ORDER BY created_at DESC LIMIT 50",
            (subject,),
        ).fetchall()
    return [dict(r) for r in rows]


def list_invoices(status: str = "") -> List[Dict[str, Any]]:
    sql = "SELECT * FROM invoices"
    args: tuple = ()
    if status:
        sql += " WHERE status=?"
        args = (status,)
    sql += " ORDER BY created_at DESC LIMIT 100"
    with _read() as conn:
        return [dict(r) for r in conn.execute(sql, args).fetchall()]


def mark_invoice_issued(invoice_no: str, status: str = "issued") -> Dict[str, Any]:
    if status not in ("issued", "rejected"):
        raise ValueError("不支持的发票状态")
    with _tx() as conn:
        row = conn.execute("SELECT status FROM invoices WHERE invoice_no=?", (invoice_no,)).fetchone()
        if not row:
            raise ValueError("发票记录不存在")
        conn.execute(
            "UPDATE invoices SET status=?, issued_at=? WHERE invoice_no=?",
            (status, int(time.time()), invoice_no),
        )
    return {"invoiceNo": invoice_no, "status": status}


def dashboard(days: int = 30) -> Dict[str, Any]:
    """运营看板：成本/调用（来自 usage）+ 订单收入 + 活跃用户 + 订阅分布 + 趋势"""
    usage = quota.usage_summary(days)
    since = int(time.time()) - max(1, min(int(days), 365)) * 86400
    with _read() as conn:
        orders = conn.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(amount_cny),0) AS revenue "
            "FROM orders WHERE status='paid' AND paid_at>?", (since,),
        ).fetchone()
        pending = conn.execute(
            "SELECT COUNT(*) AS n FROM orders WHERE status='pending'"
        ).fetchone()[0]
        subs = conn.execute(
            "SELECT plan_id, COUNT(*) AS n FROM subscriptions "
            "WHERE status='active' AND expires_at>? GROUP BY plan_id", (int(time.time()),)
        ).fetchall()
        invoice_stats = conn.execute(
            "SELECT status, COUNT(*) AS n FROM invoices GROUP BY status"
        ).fetchall()
    activity = quota.activity_trend(days)  # quota.db 独立连接，不在 billing 事务内查询
    return {
        "days": days,
        "orders": {"paid": orders["n"], "revenueCny": round(orders["revenue"], 2), "pending": pending},
        "activeUsers": activity["activeUsers"],
        "subscriptions": [dict(r) for r in subs],
        "usage": usage,
        "trend": activity["trend"],
        "invoices": {r["status"]: r["n"] for r in invoice_stats},
    }
