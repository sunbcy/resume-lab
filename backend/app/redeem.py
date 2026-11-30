"""兑换码核销（P1）：兑换码 -> 24h 通行证。

幂等设计：
  - redeem_logs 对 (code, subject) 建 UNIQUE 索引；同一账号重复核销同一码不会重复发放；
  - 核销先写占位日志、再开通行证；若开卡失败则补偿回滚，避免「用了码但没拿到额度」。

码格式：XXXX-XXXX-XXXX（12 位，去掉 0/O/1/I 等易混字符）。
无新增第三方依赖，SQLite 存 backend/data/redeem.db。
"""

import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from . import config, quota

_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "redeem.db"
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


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
            CREATE TABLE IF NOT EXISTS redeem_codes (
                code        TEXT PRIMARY KEY,
                kind        TEXT NOT NULL DEFAULT 'pass_24h',
                seconds     INTEGER NOT NULL,
                usage_limit INTEGER NOT NULL,
                max_uses    INTEGER NOT NULL,
                used_count  INTEGER NOT NULL DEFAULT 0,
                expires_at  INTEGER NOT NULL DEFAULT 0,
                note        TEXT NOT NULL DEFAULT '',
                created_at  INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS redeem_logs (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                code         TEXT NOT NULL,
                subject      TEXT NOT NULL,
                redeemed_at  INTEGER NOT NULL,
                UNIQUE(code, subject)
            );
            CREATE INDEX IF NOT EXISTS idx_redeem_logs_subject
                ON redeem_logs(subject);
            """
        )


def _new_code() -> str:
    chunk = lambda: "".join(secrets.choice(_ALPHABET) for _ in range(4))
    return f"{chunk()}-{chunk()}-{chunk()}"


def generate_codes(
    count: int,
    seconds: int = 86400,
    usage_limit: int = 50,
    max_uses: int = 1,
    valid_days: int = 30,
    note: str = "",
) -> List[Dict[str, Any]]:
    """批量生成兑换码。count 限 1..200，避免一次性刷爆数据库。"""
    count = max(1, min(int(count), 200))
    now = int(time.time())
    expires = now + max(0, int(valid_days)) * 86400 if valid_days > 0 else 0
    codes: List[Dict[str, Any]] = []
    with _tx() as conn:
        for _ in range(count):
            while True:
                code = _new_code()
                if not conn.execute(
                    "SELECT 1 FROM redeem_codes WHERE code=?", (code,)
                ).fetchone():
                    break
            conn.execute(
                "INSERT INTO redeem_codes(code, kind, seconds, usage_limit, "
                "max_uses, used_count, expires_at, note, created_at) "
                "VALUES(?, 'pass_24h', ?, ?, ?, 0, ?, ?, ?)",
                (code, seconds, usage_limit, max_uses, expires, note[:200], now),
            )
            codes.append(
                {
                    "code": code,
                    "seconds": seconds,
                    "usageLimit": usage_limit,
                    "maxUses": max_uses,
                    "expiresAt": expires,
                }
            )
    return codes


def _normalize_code(raw: str) -> str:
    code = (raw or "").strip().upper().replace(" ", "").replace("—", "-")
    if len(code) > 32:
        raise ValueError("兑换码格式不正确")
    return code


def code_info(raw: str) -> Dict[str, Any]:
    """查询兑换码状态（不消耗、不暴露给未登录用户的敏感信息）"""
    code = _normalize_code(raw)
    now = int(time.time())
    with _read() as conn:
        row = conn.execute(
            "SELECT code, seconds, usage_limit, max_uses, used_count, expires_at, note "
            "FROM redeem_codes WHERE code=?",
            (code,),
        ).fetchone()
    if not row:
        raise ValueError("兑换码不存在")
    return {
        "code": row["code"],
        "usageLimit": row["usage_limit"],
        "maxUses": row["max_uses"],
        "usedCount": row["used_count"],
        "expiresAt": row["expires_at"],
        "expired": bool(row["expires_at"] and row["expires_at"] <= now),
        "exhausted": row["used_count"] >= row["max_uses"],
        "note": row["note"],
    }


def redeem(raw_code: str, subject: str) -> Dict[str, Any]:
    """核销兑换码，为 subject 开通通行证。subject 必须来自已登录会话。"""
    code = _normalize_code(raw_code)
    subject = (subject or "").strip()
    if not subject:
        raise ValueError("请先登录后再兑换")
    now = int(time.time())

    with _tx() as conn:
        row = conn.execute(
            "SELECT code, seconds, usage_limit, max_uses, used_count, expires_at "
            "FROM redeem_codes WHERE code=?",
            (code,),
        ).fetchone()
        if not row:
            raise ValueError("兑换码不存在")
        if row["expires_at"] and row["expires_at"] <= now:
            raise ValueError("兑换码已过期")

        # 幂等优先：本账号已兑换过就直接返回，即使码已达 max_uses
        existing = conn.execute(
            "SELECT 1 FROM redeem_logs WHERE code=? AND subject=?", (code, subject)
        ).fetchone()
        if existing:
            return {"alreadyRedeemed": True, "code": code}

        if row["used_count"] >= row["max_uses"]:
            raise ValueError("兑换码已被兑换完")

        conn.execute(
            "INSERT INTO redeem_logs(code, subject, redeemed_at) VALUES(?,?,?)",
            (code, subject, now),
        )
        conn.execute(
            "UPDATE redeem_codes SET used_count=used_count+1 WHERE code=?", (code,)
        )
        seconds = row["seconds"]
        usage_limit = row["usage_limit"]

    # 开卡在独立事务；失败则补偿回滚本次占位，避免「码废了但没拿到额度」
    try:
        result = quota.grant_pass(subject, seconds, usage_limit)
    except Exception:
        with _tx() as conn:
            conn.execute(
                "DELETE FROM redeem_logs WHERE code=? AND subject=? AND redeemed_at=?",
                (code, subject, now),
            )
            conn.execute(
                "UPDATE redeem_codes SET used_count=MAX(0, used_count-1) WHERE code=?",
                (code,),
            )
        raise RuntimeError("通行证开通失败，请稍后重试")

    return {
        "alreadyRedeemed": False,
        "code": code,
        "grantedSeconds": seconds,
        "grantedUses": usage_limit,
        "quota": result,
    }
