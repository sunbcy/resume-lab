"""配额 / 通行证 / 用量记账（SQLite 标准库实现，无需新增依赖）。

subject 设计为可平滑迁移的身份标识：
  P0 匿名：device:<uuid>（前端生成并放 X-Device-Id，可被绕过，仅防普通误用）
  P1 登录：email:<addr> / phone:<number> / wx:<openid>

额度规则：
  - 免费：滚动 24h 内 3 次（按 usage_events 实际时间戳计数，不是自然日）
  - 24h 通行证：支付后写入 entitlements，有效期内优先扣通行证次数（默认 50 次上限）
  - 限速：同一 subject 两次分析至少间隔 60 秒
  - LLM 失败时调用 refund 退还预扣的次数
"""

import hashlib
import time
from contextlib import contextmanager
from pathlib import Path
from threading import RLock
from typing import Any, Dict, Iterator, Optional

from . import config

_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "quota.db"
_LOCK = RLock()

FREE_LIMIT = 3
WINDOW_SECONDS = 24 * 3600
PASS_SECONDS = 24 * 3600
PASS_LIMIT = 50
MIN_INTERVAL_SECONDS = 60


def _connect():
    import sqlite3

    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def _tx() -> Iterator[Any]:
    """写事务（BEGIN IMMEDIATE 保证并发下不超发）"""
    with _LOCK:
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
def _read() -> Iterator[Any]:
    with _LOCK:
        conn = _connect()
        try:
            yield conn
        finally:
            conn.close()


def init_db() -> None:
    with _tx() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS usage_events (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                subject        TEXT NOT NULL,
                ts             INTEGER NOT NULL,
                tier           TEXT NOT NULL,
                entitlement_id INTEGER,
                refunded       INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_events_subject_ts
                ON usage_events(subject, ts);

            CREATE TABLE IF NOT EXISTS entitlements (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                subject    TEXT NOT NULL,
                kind       TEXT NOT NULL DEFAULT 'pass_24h',
                created_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL,
                remaining  INTEGER NOT NULL,
                revoked    INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_ent_subject
                ON entitlements(subject, expires_at);

            CREATE TABLE IF NOT EXISTS usage_logs (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                subject       TEXT NOT NULL,
                ts            INTEGER NOT NULL,
                tier          TEXT NOT NULL,
                profile       TEXT NOT NULL,
                model         TEXT NOT NULL,
                input_tokens  INTEGER NOT NULL DEFAULT 0,
                output_tokens INTEGER NOT NULL DEFAULT 0,
                cost_usd      REAL NOT NULL DEFAULT 0,
                ok            INTEGER NOT NULL DEFAULT 1,
                error         TEXT
            );
            """
        )


def _tier_for_kind(kind: str) -> str:
    """权益 kind -> 模型档位：sub_pro_monthly -> pro，sub_max_monthly -> max，其余 -> paid"""
    if not kind:
        return "paid"
    if "max" in kind:
        return "max"
    if "pro" in kind:
        return "pro"
    return "paid"


def normalize_subject(raw: Optional[str], fallback: str = "") -> str:
    """校验并规范化身份标识；无有效值时按 fallback（IP+UA 摘要）生成共享标识"""
    value = (raw or "").strip()
    if value and len(value) <= 128 and all(ch.isalnum() or ch in ":-._@" for ch in value):
        return value if ":" in value else f"device:{value}"
    digest = hashlib.sha256(fallback.encode("utf-8")).hexdigest()[:16]
    return f"anon:{digest}"


def get_quota(subject: str) -> Dict[str, Any]:
    if config.FREE_MODE and not config.FREE_MODE_LIMIT:
        return {
            "tier": "free",
            "freeLimit": -1,
            "freeUsed": 0,
            "freeRemaining": -1,
            "windowSeconds": WINDOW_SECONDS,
            "resetAt": None,
            "passExpiresAt": None,
            "passRemaining": 0,
            "passLimit": -1,
            "minIntervalSeconds": 0,
            "unlimited": True,
            "note": "免费版模式：AI 分析不限制次数",
        }
    now = int(time.time())
    # 公网免费版用 FREE_MODE_LIMIT 覆盖内置的 3 次
    limit = config.FREE_MODE_LIMIT if config.FREE_MODE else FREE_LIMIT
    with _read() as conn:
        free_used = conn.execute(
            "SELECT COUNT(*) FROM usage_events "
            "WHERE subject=? AND ts>? AND refunded=0 AND tier='free'",
            (subject, now - WINDOW_SECONDS),
        ).fetchone()[0]
        ent = None
        if not config.FREE_MODE:
            ent = conn.execute(
                "SELECT id, kind, expires_at, remaining FROM entitlements "
                "WHERE subject=? AND revoked=0 AND expires_at>? AND remaining>0 "
                "ORDER BY expires_at DESC LIMIT 1",
                (subject, now),
            ).fetchone()
        last = conn.execute(
            "SELECT MAX(ts) FROM usage_events WHERE subject=? AND refunded=0",
            (subject,),
        ).fetchone()[0]

    result = {
        "tier": "free" if config.FREE_MODE else (_tier_for_kind(ent["kind"]) if ent else "free"),
        "freeLimit": limit,
        "freeUsed": min(free_used, limit),
        "freeRemaining": max(0, limit - free_used),
        "windowSeconds": WINDOW_SECONDS,
        "resetAt": (last + WINDOW_SECONDS) if last else None,
        "passExpiresAt": None if config.FREE_MODE else (ent["expires_at"] if ent else None),
        "passRemaining": 0 if config.FREE_MODE else (ent["remaining"] if ent else 0),
        "passLimit": PASS_LIMIT,
        "minIntervalSeconds": MIN_INTERVAL_SECONDS,
    }
    if config.FREE_MODE:
        result["note"] = "免费版模式：24 小时内 %d 次" % limit
    return result


def consume(subject: str) -> Dict[str, Any]:
    """预扣一次额度。成功返回 ticket（失败时用它退款）。"""
    if config.FREE_MODE and not config.FREE_MODE_LIMIT:
        # 免费版且未配置限次：不计数、不限速；无 ticket，refund() 会直接跳过
        return {
            "allowed": True,
            "tier": "free",
            "ticket": None,
            "entitlementId": None,
            "unlimited": True,
        }
    now = int(time.time())
    limit = config.FREE_MODE_LIMIT if config.FREE_MODE else FREE_LIMIT
    with _tx() as conn:
        last = conn.execute(
            "SELECT MAX(ts) FROM usage_events WHERE subject=? AND refunded=0",
            (subject,),
        ).fetchone()[0]
        if last is not None and now - last < MIN_INTERVAL_SECONDS:
            return {
                "allowed": False,
                "reason": "rate_limited",
                "retryAfter": MIN_INTERVAL_SECONDS - (now - last),
            }

        ent = None
        if not config.FREE_MODE:
            ent = conn.execute(
                "SELECT id, kind, expires_at, remaining FROM entitlements "
                "WHERE subject=? AND revoked=0 AND expires_at>? AND remaining>0 "
                "ORDER BY expires_at DESC LIMIT 1",
                (subject, now),
            ).fetchone()

        if ent:
            updated = conn.execute(
                "UPDATE entitlements SET remaining=remaining-1 WHERE id=? AND remaining>0",
                (ent["id"],),
            )
            if updated.rowcount != 1:
                return {"allowed": False, "reason": "pass_exhausted"}
            # P3 月订阅按 kind 映射到 pro/max 档，24h 通行证的 sub 计划也走对应档位
            tier, ent_id = _tier_for_kind(ent["kind"]), ent["id"]
        else:
            used = conn.execute(
                "SELECT COUNT(*) FROM usage_events "
                "WHERE subject=? AND ts>? AND refunded=0 AND tier='free'",
                (subject, now - WINDOW_SECONDS),
            ).fetchone()[0]
            if used >= limit:
                return {"allowed": False, "reason": "free_exhausted"}
            tier, ent_id = "free", None

        cursor = conn.execute(
            "INSERT INTO usage_events(subject, ts, tier, entitlement_id) VALUES(?,?,?,?)",
            (subject, now, tier, ent_id),
        )
        return {
            "allowed": True,
            "tier": tier,
            "ticket": cursor.lastrowid,
            "entitlementId": ent_id,
        }


def refund(consumed: Dict[str, Any]) -> None:
    """LLM 调用失败时退还预扣次数（不影响限速判定）"""
    if not consumed.get("allowed") or consumed.get("ticket") is None:
        return
    with _tx() as conn:
        conn.execute(
            "UPDATE usage_events SET refunded=1 WHERE id=?",
            (consumed["ticket"],),
        )
        if consumed.get("entitlementId"):
            conn.execute(
                "UPDATE entitlements SET remaining=remaining+1 WHERE id=?",
                (consumed["entitlementId"],),
            )


def record_usage(
    subject: str,
    tier: str,
    profile: str,
    model: str,
    usage: Dict[str, Any],
    ok: bool,
    error: str = "",
    cost_usd: float = 0.0,
) -> None:
    with _tx() as conn:
        conn.execute(
            "INSERT INTO usage_logs(subject, ts, tier, profile, model, "
            "input_tokens, output_tokens, cost_usd, ok, error) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                subject,
                int(time.time()),
                tier,
                profile,
                model,
                int(usage.get("prompt_tokens") or 0),
                int(usage.get("completion_tokens") or 0),
                cost_usd,
                1 if ok else 0,
                error[:500],
            ),
        )


def grant_pass_in(
    conn: Any,
    subject: str,
    seconds: int = PASS_SECONDS,
    limit: int = PASS_LIMIT,
    kind: str = "pass_24h",
) -> int:
    """在调用方事务内发放权益（供 P3 订单支付回调原子地发放通行证/月订阅）"""
    now = int(time.time())
    cursor = conn.execute(
        "INSERT INTO entitlements(subject, kind, created_at, expires_at, remaining) "
        "VALUES(?, ?, ?, ?, ?)",
        (subject, kind, now, now + seconds, limit),
    )
    return cursor.lastrowid


def grant_pass(
    subject: str,
    seconds: int = PASS_SECONDS,
    limit: int = PASS_LIMIT,
    kind: str = "pass_24h",
) -> Dict[str, Any]:
    """开通通行证 / 月订阅权益（kind 见 billing 档位）"""
    with _tx() as conn:
        grant_pass_in(conn, subject, seconds, limit, kind=kind)
    return get_quota(subject)


def usage_summary(days: int = 30) -> Dict[str, Any]:
    """按档位/模型聚合成本与 token，供内测阶段核算（管理接口调用）"""
    since = int(time.time()) - max(1, min(int(days), 365)) * 86400
    with _read() as conn:
        totals = conn.execute(
            "SELECT COUNT(*) AS calls, SUM(ok) AS ok_calls, "
            "COALESCE(SUM(input_tokens),0) AS input_tokens, "
            "COALESCE(SUM(output_tokens),0) AS output_tokens, "
            "COALESCE(SUM(cost_usd),0) AS cost_usd "
            "FROM usage_logs WHERE ts>?",
            (since,),
        ).fetchone()
        by_model = conn.execute(
            "SELECT model, tier, COUNT(*) AS calls, "
            "COALESCE(SUM(input_tokens),0) AS input_tokens, "
            "COALESCE(SUM(output_tokens),0) AS output_tokens, "
            "COALESCE(SUM(cost_usd),0) AS cost_usd "
            "FROM usage_logs WHERE ts>? GROUP BY model, tier ORDER BY cost_usd DESC",
            (since,),
        ).fetchall()
    return {
        "days": days,
        "calls": totals["calls"],
        "okCalls": totals["ok_calls"] or 0,
        "inputTokens": totals["input_tokens"],
        "outputTokens": totals["output_tokens"],
        "costUsd": round(totals["cost_usd"], 4),
        "byModel": [dict(row) for row in by_model],
    }


def revoke_by_subject_plan(subject: str, plan_id: str) -> int:
    """退款后撤销该用户对应档位的有效权益，返回撤销条数"""
    kind = f"sub_{plan_id}" if plan_id in ("pro_monthly", "max_monthly") else "pass_24h"
    now = int(time.time())
    with _tx() as conn:
        cur = conn.execute(
            "UPDATE entitlements SET revoked=1, remaining=0 "
            "WHERE subject=? AND kind=? AND revoked=0 AND expires_at>?",
            (subject, kind, now),
        )
        return cur.rowcount


def activity_trend(days: int = 30) -> Dict[str, Any]:
    """活跃用户数与按天调用/成本趋势（供 P3 运营看板）"""
    since = int(time.time()) - max(1, min(int(days), 365)) * 86400
    with _read() as conn:
        active = conn.execute(
            "SELECT COUNT(DISTINCT subject) AS n FROM usage_logs WHERE ts>?", (since,)
        ).fetchone()[0]
        trend = conn.execute(
            "SELECT date(ts,'unixepoch','localtime') AS day, COUNT(*) AS calls, "
            "COALESCE(SUM(cost_usd),0) AS cost_usd "
            "FROM usage_logs WHERE ts>? GROUP BY day ORDER BY day",
            (since,),
        ).fetchall()
    return {"activeUsers": active, "trend": [dict(r) for r in trend]}
