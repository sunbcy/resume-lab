/** 邮箱验证码登录接口层（P1） */

export interface AuthConfig {
  enabled: boolean;
  /** smtp = 真实发信；dev = 验证码写入后端日志 */
  mode: 'smtp' | 'dev';
  /** 后端是否配置了 GitHub OAuth App */
  githubEnabled?: boolean;
  /** 验证码位数（默认 6，可通过 AUTH_CODE_LENGTH 配置） */
  codeLength?: number;
}

export interface SendCodeResult {
  email: string;
  sent: boolean;
  cooldown: number;
  mode: 'smtp' | 'dev' | 'cooldown';
  /** 仅 dev 且后端开启回显时有值，用于无 SMTP 自测 */
  devCode?: string | null;
  expiresIn?: number;
}

export interface LoginResult {
  token: string;
  subject: string;
  email: string;
  expiresIn: number;
}

export interface Session {
  loggedIn: boolean;
  email: string;
  subject: string;
  expiresAt: number;
  authEnabled: boolean;
}

export const AUTH_TOKEN_KEY = 'resume-auth-token';

export function getAuthToken(): string {
  try {
    return localStorage.getItem(AUTH_TOKEN_KEY) ?? '';
  } catch {
    return '';
  }
}

export function setAuthToken(token: string) {
  try {
    if (token) localStorage.setItem(AUTH_TOKEN_KEY, token);
    else localStorage.removeItem(AUTH_TOKEN_KEY);
  } catch {
    /* localStorage 不可用时忽略 */
  }
}

function authHeaders(): Record<string, string> {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function parseError(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: string };
    return data.detail ?? `HTTP ${res.status}`;
  } catch {
    return `HTTP ${res.status}`;
  }
}

export async function fetchAuthConfig(): Promise<AuthConfig | null> {
  try {
    const res = await fetch('/api/auth/config');
    return res.ok ? ((await res.json()) as AuthConfig) : null;
  } catch {
    return null;
  }
}

export async function sendCode(email: string): Promise<SendCodeResult> {
  const res = await fetch('/api/auth/send-code', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as SendCodeResult;
}

export async function verifyCode(email: string, code: string): Promise<LoginResult> {
  const res = await fetch('/api/auth/verify-code', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, code }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as LoginResult;
}

/** 获取 GitHub 授权跳转地址；未配置时抛错 */
export async function fetchGithubAuthUrl(): Promise<string> {
  const res = await fetch('/api/auth/github/start');
  if (!res.ok) throw new Error(await parseError(res));
  return ((await res.json()) as { url: string }).url;
}

/** 处理 OAuth 回调：demo 环境走 GET；SPA 直接传 code/state 换 token */
export async function exchangeGithubCode(code: string, state: string): Promise<LoginResult> {
  const res = await fetch('/api/auth/github/exchange', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code, state }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as LoginResult;
}

/** 消费 URL fragment 中的 auth_token / auth_error，读取后清理地址栏 */
export function consumeAuthFragment(): { token: string; error: string } {
  if (typeof window === 'undefined') return { token: '', error: '' };
  const hash = window.location.hash || '';
  if (!hash.includes('auth_token=') && !hash.includes('auth_error=')) {
    return { token: '', error: '' };
  }
  const params = new URLSearchParams(hash.replace(/^#/, ''));
  const token = params.get('auth_token') ?? '';
  const error = params.get('auth_error') ?? '';
  // 清理 fragment，避免 token 留在地址栏/历史记录
  window.history.replaceState(null, '', window.location.pathname + window.location.search);
  return { token, error };
}

export async function fetchSession(): Promise<Session | null> {
  try {
    const res = await fetch('/api/auth/me', { headers: authHeaders() });
    return res.ok ? ((await res.json()) as Session) : null;
  } catch {
    return null;
  }
}

export async function logout(): Promise<void> {
  try {
    await fetch('/api/auth/logout', { method: 'POST', headers: authHeaders() });
  } catch {
    /* 登出失败也清除本地 token */
  }
  setAuthToken('');
}
