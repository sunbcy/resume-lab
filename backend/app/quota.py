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


def normalize_subject(raw: Optional[str], fallback: str = "") -> str:
    """校验并规范化身份标识；无有效值时按 fallback（IP+UA 摘要）生成共享标识"""
    value = (raw or "").strip()
    if value and len(value) <= 128 and all(ch.isalnum() or ch in ":-._@" for ch in value):
        return value if ":" in value else f"device:{value}"
    digest = hashlib.sha256(fallback.encode("utf-8")).hexdigest()[:16]
    return f"anon:{digest}"


def get_quota(subject: str) -> Dict[str, Any]:
    now = int(time.time())
    with _read() as conn:
        free_used = conn.execute(
            "SELECT COUNT(*) FROM usage_events "
            "WHERE subject=? AND ts>? AND refunded=0 AND tier='free'",
            (subject, now - WINDOW_SECONDS),
        ).fetchone()[0]
        ent = conn.execute(
            "SELECT id, expires_at, remaining FROM entitlements "
            "WHERE subject=? AND revoked=0 AND expires_at>? AND remaining>0 "
            "ORDER BY expires_at DESC LIMIT 1",
            (subject, now),
        ).fetchone()
        last = conn.execute(
            "SELECT MAX(ts) FROM usage_events WHERE subject=? AND refunded=0",
            (subject,),
        ).fetchone()[0]

    return {
        "tier": "paid" if ent else "free",
        "freeLimit": FREE_LIMIT,
        "freeUsed": min(free_used, FREE_LIMIT),
        "freeRemaining": max(0, FREE_LIMIT - free_used),
        "windowSeconds": WINDOW_SECONDS,
        "resetAt": (last + WINDOW_SECONDS) if last else None,
        "passExpiresAt": ent["expires_at"] if ent else None,
        "passRemaining": ent["remaining"] if ent else 0,
        "passLimit": PASS_LIMIT,
        "minIntervalSeconds": MIN_INTERVAL_SECONDS,
    }


def consume(subject: str) -> Dict[str, Any]:
    """预扣一次额度。成功返回 ticket（失败时用它退款）。"""
    now = int(time.time())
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

        ent = conn.execute(
            "SELECT id, expires_at, remaining FROM entitlements "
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
            tier, ent_id = "paid", ent["id"]
        else:
            used = conn.execute(
                "SELECT COUNT(*) FROM usage_events "
                "WHERE subject=? AND ts>? AND refunded=0 AND tier='free'",
                (subject, now - WINDOW_SECONDS),
            ).fetchone()[0]
            if used >= FREE_LIMIT:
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
    if not consumed.get("allowed"):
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


def grant_pass(
    subject: str,
    seconds: int = PASS_SECONDS,
    limit: int = PASS_LIMIT,
) -> Dict[str, Any]:
    """开通 24h 通行证（P1 支付回调 / 兑换码核销调用，P0 用管理接口验证）"""
    now = int(time.time())
    with _tx() as conn:
        conn.execute(
            "INSERT INTO entitlements(subject, kind, created_at, expires_at, remaining) "
            "VALUES(?, 'pass_24h', ?, ?, ?)",
            (subject, now, now + seconds, limit),
        )
    return get_quota(subject)
