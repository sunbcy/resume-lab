"""邮箱验证码登录骨架（P1）。

设计：
  - CODE_LENGTH 位随机验证码（默认 6，可通过 AUTH_CODE_LENGTH 配置），10 分钟有效，
    同邮箱 60s 冷却，最多 5 次错误尝试；校验按哈希比对，前端不假设固定位数；
  - 验证码只存服务端 SQLite（不明文返回；dev 模式可通过 DEV_AUTH_CODE 开关回显便于自测）；
  - 登录成功签发随机 token（secrets.token_urlsafe），session 14 天有效，存 SQLite；
  - 邮件发送：配置了 SMTP 则真实发送，否则 dev 模式仅写日志（不阻断开发）；
  - 身份对外用 email:<地址>，与配额 subject 直接对齐。

无新增第三方依赖：SMTP 用标准库 smtplib，密码学随机用 secrets。
"""

import hashlib
import os
import re
import secrets
import smtplib
import sqlite3
import time
from contextlib import contextmanager
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

from . import config

_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "auth.db"

CODE_TTL = 10 * 60
SEND_COOLDOWN = 60
MAX_ATTEMPTS = 5
SESSION_TTL = 14 * 24 * 3600
# 验证码位数：默认 6，可通过环境变量改（如 8）；校验按哈希比对，不依赖固定位数
CODE_LENGTH = max(4, min(10, int(os.getenv("AUTH_CODE_LENGTH", "6"))))
_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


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
            CREATE TABLE IF NOT EXISTS email_codes (
                email       TEXT PRIMARY KEY,
                code_hash   TEXT NOT NULL,
                expires_at  INTEGER NOT NULL,
                sent_at     INTEGER NOT NULL,
                attempts    INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token       TEXT PRIMARY KEY,
                subject     TEXT NOT NULL,
                email       TEXT NOT NULL,
                created_at  INTEGER NOT NULL,
                expires_at  INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_subject
                ON sessions(subject);

            CREATE TABLE IF NOT EXISTS oauth_states (
                state      TEXT PRIMARY KEY,
                provider   TEXT NOT NULL DEFAULT 'github',
                created_at INTEGER NOT NULL,
                used       INTEGER NOT NULL DEFAULT 0
            );
            """
        )


def normalize_email(raw: str) -> str:
    email = (raw or "").strip().lower()
    if not email or len(email) > 254 or not _EMAIL_RE.match(email):
        raise ValueError("邮箱格式不正确")
    return email


def subject_of(email: str) -> str:
    return f"email:{normalize_email(email)}"


def _hash_code(email: str, code: str) -> str:
    """加盐哈希，避免数据库泄露直接拿到验证码"""
    salt = config.AUTH_CODE_SALT or "resume-lab-dev-salt"
    return hashlib.sha256(f"{salt}|{email}|{code}".encode("utf-8")).hexdigest()


def send_mail(to: str, subject: str, body: str) -> str:
    """发邮件，返回 'smtp' / 'dev'。未配 SMTP_HOST 时走 dev（仅日志）。"""
    if not config.SMTP_HOST:
        print(f"[auth][DEV] -> {to} | {subject} | {body}", flush=True)
        return "dev"

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = config.SMTP_FROM or config.SMTP_USER or "noreply@resume-lab.local"
    msg["To"] = to
    msg.set_content(body)

    try:
        if config.SMTP_PORT == 465:
            # 465 直接 SSL（QQ / 163 常用）
            with smtplib.SMTP_SSL(
                config.SMTP_HOST, config.SMTP_PORT, timeout=10
            ) as smtp:
                if config.SMTP_USER:
                    smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
                smtp.send_message(msg)
        else:
            # 587 / 25 用 STARTTLS；服务器不支持 TLS 时回退明文（内网中继场景）
            with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=10) as smtp:
                try:
                    smtp.starttls()
                except smtplib.SMTPNotSupportedError:
                    pass
                if config.SMTP_USER:
                    smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
                smtp.send_message(msg)
        return "smtp"
    except Exception as exc:  # noqa: BLE001
        print(f"[auth] SMTP 发送失败（{to}）: {exc}", flush=True)
        raise RuntimeError(f"邮件发送失败：{exc}")


def _send_email(to: str, code: str) -> str:
    """发送登录验证码，返回发送模式供前端提示。

    格式要点（避免桌面通知误读）：
    - 有效期数字放在验证码之前，通知折叠预览时不会把验证码和下一行的
      "10 分钟内有效" 连成一串误认作 8 位；
    - 验证码用全角括号包裹，与前后数字物理隔开；
    - 主题也带有效期，锁屏通知只看主题也能识别。
    """
    minutes = CODE_TTL // 60
    return send_mail(
        to,
        f"Resume Lab 登录验证码（{minutes} 分钟内有效）",
        (
            f"本次验证码 {minutes} 分钟内有效。\n\n"
            f"你的验证码是：【{code}】\n\n"
            "请勿转发；若非本人操作，请忽略本邮件。"
        ),
    )


def send_code(raw_email: str) -> Dict[str, Any]:
    """发送验证码；返回是否 dev 模式与冷却结束时间"""
    if not config.AUTH_ENABLED:
        raise RuntimeError("邮箱登录未启用")
    email = normalize_email(raw_email)
    now = int(time.time())

    with _tx() as conn:
        row = conn.execute(
            "SELECT sent_at, expires_at FROM email_codes WHERE email=?", (email,)
        ).fetchone()
        if row and now - row["sent_at"] < SEND_COOLDOWN:
            return {
                "email": email,
                "sent": False,
                "cooldown": SEND_COOLDOWN - (now - row["sent_at"]),
                "mode": "cooldown",
            }
        code = f"{secrets.randbelow(10 ** CODE_LENGTH):0{CODE_LENGTH}d}"
        conn.execute(
            "INSERT INTO email_codes(email, code_hash, expires_at, sent_at, attempts) "
            "VALUES(?,?,?,?,0) "
            "ON CONFLICT(email) DO UPDATE SET code_hash=excluded.code_hash, "
            "expires_at=excluded.expires_at, sent_at=excluded.sent_at, attempts=0",
            (email, _hash_code(email, code), now + CODE_TTL, now),
        )

    mode = _send_email(email, code)
    return {
        "email": email,
        "sent": True,
        "cooldown": SEND_COOLDOWN,
        "mode": mode,
        # 仅 dev 且显式开启回显时返回验证码，便于无 SMTP 环境自测
        "devCode": code if (mode == "dev" and config.AUTH_DEV_CODE) else None,
        "expiresIn": CODE_TTL,
    }


def verify_code(raw_email: str, code: str) -> Dict[str, Any]:
    """校验验证码并签发 session token"""
    if not config.AUTH_ENABLED:
        raise RuntimeError("邮箱登录未启用")
    email = normalize_email(raw_email)
    code = (code or "").strip()
    now = int(time.time())

    with _tx() as conn:
        row = conn.execute(
            "SELECT code_hash, expires_at, attempts FROM email_codes WHERE email=?",
            (email,),
        ).fetchone()
        if not row or row["expires_at"] <= now:
            raise ValueError("验证码已过期，请重新发送")
        if row["attempts"] >= MAX_ATTEMPTS:
            raise ValueError("尝试次数过多，请重新发送验证码")
        if not secrets.compare_digest(row["code_hash"], _hash_code(email, code)):
            conn.execute(
                "UPDATE email_codes SET attempts=attempts+1 WHERE email=?", (email,)
            )
            raise ValueError("验证码不正确")
        conn.execute("DELETE FROM email_codes WHERE email=?", (email,))

        subject = subject_of(email)
        token = _issue_session(conn, subject, email, now)

    return {
        "token": token,
        "subject": subject,
        "email": email,
        "expiresIn": SESSION_TTL,
    }


def _issue_session(conn: sqlite3.Connection, subject: str, email: str, now: int) -> str:
    """签发 session token（调用方需处于事务中）"""
    token = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO sessions(token, subject, email, created_at, expires_at) "
        "VALUES(?,?,?,?,?)",
        (token, subject, email, now, now + SESSION_TTL),
    )
    return token


def resolve_token(token: str) -> Optional[Dict[str, Any]]:
    """按 token 查有效 session；过期/不存在返回 None"""
    token = (token or "").strip()
    if not token:
        return None
    now = int(time.time())
    with _read() as conn:
        row = conn.execute(
            "SELECT token, subject, email, expires_at FROM sessions WHERE token=?",
            (token,),
        ).fetchone()
    if not row or row["expires_at"] <= now:
        return None
    return {
        "token": row["token"],
        "subject": row["subject"],
        "email": row["email"],
        "expiresAt": row["expires_at"],
    }


def revoke_token(token: str) -> None:
    token = (token or "").strip()
    if not token:
        return
    with _tx() as conn:
        conn.execute("DELETE FROM sessions WHERE token=?", (token,))


# ==================== GitHub OAuth ====================
GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_USER_URL = "https://api.github.com/user"
GITHUB_EMAILS_URL = "https://api.github.com/user/emails"
OAUTH_STATE_TTL = 10 * 60


def github_configured() -> bool:
    return bool(config.GITHUB_CLIENT_ID and config.GITHUB_CLIENT_SECRET)


def github_authorize_url() -> str:
    """生成授权跳转 URL，并落 state（10 分钟有效、一次性）防 CSRF"""
    if not github_configured():
        raise RuntimeError("GitHub OAuth 未配置")
    state = secrets.token_urlsafe(24)
    now = int(time.time())
    with _tx() as conn:
        conn.execute(
            "INSERT INTO oauth_states(state, provider, created_at, used) "
            "VALUES(?, 'github', ?, 0)",
            (state, now),
        )
    from urllib.parse import urlencode

    params = {
        "client_id": config.GITHUB_CLIENT_ID,
        "redirect_uri": config.GITHUB_CALLBACK_URL,
        "scope": "read:user user:email",
        "state": state,
        "allow_signup": "true",
    }
    return f"{GITHUB_AUTHORIZE_URL}?{urlencode(params)}"


async def github_exchange(code: str, state: str) -> Dict[str, Any]:
    """用回调的 code+state 换取 GitHub 用户，签发本系统 session"""
    import httpx

    if not github_configured():
        raise RuntimeError("GitHub OAuth 未配置")
    now = int(time.time())

    # 校验并消费 state（一次性）
    with _tx() as conn:
        row = conn.execute(
            "SELECT created_at, used FROM oauth_states WHERE state=? AND provider='github'",
            (state,),
        ).fetchone()
        if not row:
            raise ValueError("无效的 OAuth state，请重新发起登录")
        if row["used"] or now - row["created_at"] > OAUTH_STATE_TTL:
            conn.execute("DELETE FROM oauth_states WHERE state=?", (state,))
            raise ValueError("OAuth 授权已过期或已使用，请重新发起登录")
        conn.execute("UPDATE oauth_states SET used=1 WHERE state=?", (state,))

    async with httpx.AsyncClient(timeout=15) as client:
        token_res = await client.post(
            GITHUB_TOKEN_URL,
            data={
                "client_id": config.GITHUB_CLIENT_ID,
                "client_secret": config.GITHUB_CLIENT_SECRET,
                "code": code,
                "redirect_uri": config.GITHUB_CALLBACK_URL,
            },
            headers={"Accept": "application/json"},
        )
        if token_res.status_code >= 400:
            raise RuntimeError(f"GitHub 换取 token 失败（{token_res.status_code}）")
        token_data = token_res.json()
        access_token = token_data.get("access_token")
        if not access_token:
            raise RuntimeError(token_data.get("error_description") or "GitHub 未返回 access_token")

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "resume-lab",
        }
        user_res = await client.get(GITHUB_USER_URL, headers=headers)
        if user_res.status_code >= 400:
            raise RuntimeError(f"获取 GitHub 用户信息失败（{user_res.status_code}）")
        user = user_res.json()
        gh_id = user.get("id")
        if not gh_id:
            raise RuntimeError("GitHub 用户信息缺少 id")

        # 邮箱可能为空（用户设为私有），尝试拉公开邮箱；仍无则用 noreply 占位
        email = (user.get("email") or "").strip().lower()
        if not email:
            emails_res = await client.get(GITHUB_EMAILS_URL, headers=headers)
            if emails_res.status_code < 400:
                for item in emails_res.json():
                    if isinstance(item, dict) and item.get("primary") and item.get("email"):
                        email = item["email"].strip().lower()
                        break
        login = (user.get("login") or "user").strip()
        email = email or f"{login}@users.noreply.github.com"

    subject = f"github:{gh_id}"
    with _tx() as conn:
        token = _issue_session(conn, subject, email, int(time.time()))
    return {
        "token": token,
        "subject": subject,
        "email": email,
        "login": login,
        "expiresIn": SESSION_TTL,
    }
