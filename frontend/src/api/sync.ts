/** P2 云端同步接口层（需登录） */
import { getAuthToken } from './auth';

export type SyncKind = 'config' | 'versions' | 'aiRecords';

export interface SyncSnapshot<T = unknown> {
  payload: T;
  updatedAt: number;
}

export type SyncBundle = Partial<Record<SyncKind, SyncSnapshot>>;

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

export async function uploadSnapshot<T>(
  kind: SyncKind,
  payload: T,
  updatedAt?: number,
): Promise<SyncSnapshot> {
  const res = await fetch('/api/sync/upload', {
    method: 'POST',
    headers: headers(),
    body: JSON.stringify({ kind, payload, updatedAt }),
  });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as SyncSnapshot;
}

export async function downloadSnapshot(kind?: SyncKind): Promise<SyncBundle> {
  const query = kind ? `?kind=${encodeURIComponent(kind)}` : '';
  const res = await fetch(`/api/sync/download${query}`, { headers: headers() });
  if (!res.ok) throw new Error(await parseError(res));
  return (await res.json()) as SyncBundle;
}
