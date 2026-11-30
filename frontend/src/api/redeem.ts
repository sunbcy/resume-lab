/** 兑换码核销接口（P1） */
import { getAuthToken } from './auth';

export interface RedeemResult {
  alreadyRedeemed: boolean;
  code: string;
  grantedSeconds?: number;
  grantedUses?: number;
  quota?: Record<string, unknown>;
}

export interface CodeInfo {
  code: string;
  usageLimit: number;
  maxUses: number;
  usedCount: number;
  expiresAt: number;
  expired: boolean;
  exhausted: boolean;
  note: string;
}

function headers(): Record<string, string> {
  const token = getAuthToken();
  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

async function parseError(res: Response): Promise<string> {
  try {
    return ((await res.json()) as { detail?: string }).detail ?? `HTTP ${res.status}`;
  } catch {
    return `HTTP ${res.status}`;
  }
}

export async function redeemCode(code: string): Promise<RedeemResult> {
  const res = await fetch('/api/redeem', {
    method: 'POST',
    headers: headers(),
    body: JSON.stringify({ code: code.trim().toUpperCase() }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as RedeemResult;
}

export async function fetchCodeInfo(code: string): Promise<CodeInfo> {
  const res = await fetch(`/api/redeem/info?code=${encodeURIComponent(code.trim().toUpperCase())}`);
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as CodeInfo;
}
