"""P2 历史 / AI 记录云端同步（登录态，按 subject 隔离，SQLite 存储）。

设计：
  - 一张 snapshots 表存 JSON 快照，kind ∈ {config, versions, aiRecords}；
  - 上传采用「整包替换 + updatedAt 时间戳」，拉取时前端自行按 updatedAt 决定覆盖方向；
  - 每个 subject/kind 只保留最新一份；管理员可清；无新增依赖。
"""

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "sync.db"
KINDS = ("config", "versions", "aiRecords")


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
            CREATE TABLE IF NOT EXISTS snapshots (
                subject    TEXT NOT NULL,
                kind       TEXT NOT NULL,
                payload    TEXT NOT NULL,
                updated_at INTEGER NOT NULL,
                PRIMARY KEY (subject, kind)
            );
            CREATE INDEX IF NOT EXISTS idx_snapshots_subject
                ON snapshots(subject);
            """
        )


def validate_kind(kind: str) -> str:
    if kind not in KINDS:
        raise ValueError(f"不支持的同步类型：{kind}")
    return kind


def upload(subject: str, kind: str, payload: Any, client_updated_at: Optional[int]) -> Dict[str, Any]:
    """整包替换。返回服务端 updatedAt；用客户端时间戳做冲突检测。"""
    if not subject:
        raise ValueError("请先登录")
    kind = validate_kind(kind)
    now = int(time.time())
    with _tx() as conn:
        row = conn.execute(
            "SELECT updated_at FROM snapshots WHERE subject=? AND kind=?", (subject, kind)
        ).fetchone()
        server_ts = row["updated_at"] if row else 0
        # 客户端基于过期快照提交时拒绝，避免覆盖云端更新
        if client_updated_at is not None and client_updated_at < server_ts:
            raise ValueError("云端存在更新的数据，请先拉取后再同步")
        body = json.dumps(payload, ensure_ascii=False)
        conn.execute(
            "INSERT INTO snapshots(subject, kind, payload, updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(subject, kind) DO UPDATE SET payload=excluded.payload, "
            "updated_at=excluded.updated_at",
            (subject, kind, body, now),
        )
    return {"subject": subject, "kind": kind, "updatedAt": now}


def download(subject: str, kind: Optional[str] = None) -> Dict[str, Any]:
    """拉取单个或全部类型的最新快照"""
    if not subject:
        raise ValueError("请先登录")
    with _read() as conn:
        if kind:
            kind = validate_kind(kind)
            row = conn.execute(
                "SELECT kind, payload, updated_at FROM snapshots WHERE subject=? AND kind=?",
                (subject, kind),
            ).fetchone()
            rows = [row] if row else []
        else:
            rows = conn.execute(
                "SELECT kind, payload, updated_at FROM snapshots WHERE subject=?", (subject,)
            ).fetchall()
    result: Dict[str, Any] = {}
    for row in rows:
        result[row["kind"]] = {
            "payload": json.loads(row["payload"]),
            "updatedAt": row["updated_at"],
        }
    return result
