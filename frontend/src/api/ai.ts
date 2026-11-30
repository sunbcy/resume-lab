import type { ResumeConfig } from '@/types/resume';
import { getAuthToken } from './auth';

function authHeader(): Record<string, string> {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export type AiSection = 'polish' | 'glossary' | 'plan';

export interface AiReviewRequest {
  config: ResumeConfig;
  jd: string;
  goal: string;
  industry: string;
  city: string;
  window: string;
  lang: string;
  sections: AiSection[];
}

export interface AiSource {
  title: string;
  url: string;
  snippet: string;
}

export interface AiIssue {
  severity: string;
  path: string;
  message: string;
}

export interface AiRewrite {
  id: string;
  path: string;
  before: string;
  after: string;
  reason: string;
}

export interface AiGlossary {
  from: string;
  to: string;
  reason: string;
}

export interface AiGap {
  skill: string;
  required: string;
  current: string;
  gap: string;
}

export interface AiPlanStage {
  period: string;
  focus: string;
  items: string[];
  deliverable: string;
}

export interface AiPlan {
  target?: string;
  gapMatrix: AiGap[];
  stages: AiPlanStage[];
  resources: string[];
}

export interface AiReviewResult {
  summary: string;
  sources: AiSource[];
  industryNotes: string[];
  issues: AiIssue[];
  rewrites: AiRewrite[];
  glossary: AiGlossary[];
  plan: AiPlan;
  warnings: string[];
  /** 解析失败时保留的模型原始输出（正常为空） */
  rawText?: string;
  /** 本次调用后的额度快照 */
  quota?: QuotaInfo;
  /** 本次档位：free / paid / local */
  tier?: string;
}

/** 一次 AI 分析的完整存档（localStorage，按 user 隔离） */
export interface AiAnalysisRecord {
  id: string;
  createdAt: number;
  name: string;
  /** 本次分析的输入，便于回溯当时的 JD 与筛选条件 */
  input: {
    jd: string;
    goal: string;
    industry: string;
    city: string;
    window: string;
    lang: string;
    sections: AiSection[];
  };
  /** 完整分析结果：diff 建议 / 问题 / 术语 / 学习计划 / 来源 */
  result: AiReviewResult;
  /** 分析时（应用改写前）的简历快照 */
  configSnapshot: ResumeConfig;
  /** 应用改写建议后的简历快照；老记录可能没有此字段 */
  appliedConfigSnapshot?: ResumeConfig;
  /** 已被应用的改写 id，用于回显进度 */
  appliedIds: string[];
  pinned?: boolean;
}

export interface AiStatus {
  configured: boolean;
  model: string;
  baseUrl: string;
  noThink: boolean;
  jsonMode: boolean;
  search: string;
  searchConfigured: boolean;
  /** 当前模型档位：local（本地 fallback）/ cloud（已接入云端） */
  mode?: string;
  cloudReady?: boolean;
  freeModel?: string;
  paidModel?: string;
  warning?: string;
}

/** 当前身份的额度快照 */
export interface QuotaInfo {
  tier: string; // 'free' | 'paid' | 'local'
  freeLimit: number;
  freeUsed: number;
  freeRemaining: number;
  windowSeconds: number;
  resetAt: number | null;
  passExpiresAt: number | null;
  passRemaining: number;
  passLimit: number;
  minIntervalSeconds: number;
  unlimited?: boolean;
  note?: string;
}

/** 匿名设备标识（P0 用，P1 登录后由后端身份替代）。存 localStorage，稳定且可清除 */
export function getDeviceId(): string {
  const KEY = 'resume-device-id';
  try {
    let v = localStorage.getItem(KEY);
    if (!v) {
      v = `device-${(crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`)}`;
      localStorage.setItem(KEY, v);
    }
    return v;
  } catch {
    return `device-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  }
}

/** 调用后端 AI 分析接口；错误详情优先展示后端返回的 detail */
export async function reviewResume(
  payload: AiReviewRequest,
  signal?: AbortSignal,
  deviceId?: string,
): Promise<AiReviewResult> {
  const res = await fetch('/api/ai/review', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(deviceId ? { 'X-Device-Id': deviceId } : {}),
      ...authHeader(),
    },
    body: JSON.stringify(payload),
    signal,
  });
  if (!res.ok) {
    let detail = '';
    try {
      detail = (await res.json() as { detail?: string }).detail ?? '';
    } catch {
      /* 响应体非 JSON，使用兜底文案 */
    }
    throw new Error(detail || `AI 分析失败（HTTP ${res.status}）`);
  }
  return (await res.json()) as AiReviewResult;
}

/** 查询当前身份额度（不消耗次数） */
export async function fetchQuota(deviceId: string): Promise<QuotaInfo | null> {
  try {
    const res = await fetch('/api/ai/quota', {
      headers: {
        ...(deviceId ? { 'X-Device-Id': deviceId } : {}),
        ...authHeader(),
      },
    });
    return res.ok ? ((await res.json()) as QuotaInfo) : null;
  } catch {
    return null;
  }
}

/** 后端不可用时返回 null，前端据此提示需要启动后端 / 配置 key */
export async function fetchAiStatus(): Promise<AiStatus | null> {
  try {
    const res = await fetch('/api/ai/status');
    if (!res.ok) return null;
    const data = (await res.json()) as AiStatus;
    return data;
  } catch {
    return null;
  }
}
