import type { ResumeConfig, ResumeVersion } from '@/types/resume';
import type { AiAnalysisRecord } from '@/api/ai';

export const LOCAL_KEY = (user?: string) => `${user ?? ''}resume-config`;

export function readLocalConfig(user?: string): ResumeConfig | null {
  if (typeof localStorage === 'undefined') return null;
  const raw = localStorage.getItem(LOCAL_KEY(user));
  if (!raw) return null;
  try {
    return JSON.parse(raw) as ResumeConfig;
  } catch {
    return null;
  }
}

export function writeLocalConfig(user: string | undefined, config: ResumeConfig) {
  if (typeof localStorage === 'undefined') return;
  try {
    localStorage.setItem(LOCAL_KEY(user), JSON.stringify(config));
  } catch {
    // 头像等字段可能含较大 DataURL，超出 localStorage 配额时静默忽略，避免中断更新流程
  }
}

export function clearLocalConfig(user?: string) {
  if (typeof localStorage === 'undefined') return;
  localStorage.removeItem(LOCAL_KEY(user));
}

/** 历史版本列表的 localStorage key（按 user 隔离；无 user 时用 anon） */
export const VERSION_KEY = (user?: string) => `${user ?? 'anon'}-resume-versions`;

export function readVersions(user?: string): ResumeVersion[] {
  if (typeof localStorage === 'undefined') return [];
  const raw = localStorage.getItem(VERSION_KEY(user));
  if (!raw) return [];
  try {
    const arr = JSON.parse(raw);
    return Array.isArray(arr) ? (arr as ResumeVersion[]) : [];
  } catch {
    return [];
  }
}

export function writeVersions(user: string | undefined, versions: ResumeVersion[]) {
  if (typeof localStorage === 'undefined') return;
  try {
    localStorage.setItem(VERSION_KEY(user), JSON.stringify(versions));
  } catch {
    // 历史版本同样可能超出配额，静默忽略
  }
}

/** 历史版本面板常驻开关（全局 UI 偏好，不随 user 切换；默认展开） */
export const HISTORY_OPEN_KEY = 'resume-history-panel-open';

export function readHistoryOpen(): boolean {
  if (typeof localStorage === 'undefined') return true;
  const raw = localStorage.getItem(HISTORY_OPEN_KEY);
  if (raw === null) return true; // 默认常驻展开
  return raw === '1';
}

export function writeHistoryOpen(open: boolean) {
  if (typeof localStorage === 'undefined') return;
  try {
    localStorage.setItem(HISTORY_OPEN_KEY, open ? '1' : '0');
  } catch {
    // UI 偏好写入失败不影响主流程
  }
}

/** 用户选择的模板（按 user 隔离，避免刷新后回退到示例自带模板） */
export const TEMPLATE_KEY = (user?: string) =>
  `${user ?? 'anon'}-resume-template`;

export function readTemplate(user?: string): string | null {
  if (typeof localStorage === 'undefined') return null;
  return localStorage.getItem(TEMPLATE_KEY(user));
}

export function writeTemplate(user: string | undefined, template: string) {
  if (typeof localStorage === 'undefined') return;
  try {
    localStorage.setItem(TEMPLATE_KEY(user), template);
  } catch {
    // 偏好写入失败不影响主流程
  }
}

/** 左侧页签：互斥（历史版本 / AI 分析记录 / 都收起） */
export type SidePanel = 'none' | 'history' | 'ai';
export const SIDE_PANEL_KEY = 'resume-side-panel';

export function readSidePanel(): SidePanel | null {
  if (typeof localStorage === 'undefined') return null;
  const raw = localStorage.getItem(SIDE_PANEL_KEY);
  return raw === 'none' || raw === 'history' || raw === 'ai' ? raw : null;
}

export function writeSidePanel(panel: SidePanel) {
  if (typeof localStorage === 'undefined') return;
  try {
    localStorage.setItem(SIDE_PANEL_KEY, panel);
  } catch {
    // UI 偏好写入失败不影响主流程
  }
}

/** AI 分析记录（按 user 隔离） */
export const AI_RECORD_KEY = (user?: string) =>
  `${user ?? 'anon'}-ai-analysis-records`;

export function readAiRecords(user?: string): AiAnalysisRecord[] {
  if (typeof localStorage === 'undefined') return [];
  const raw = localStorage.getItem(AI_RECORD_KEY(user));
  if (!raw) return [];
  try {
    const arr = JSON.parse(raw);
    return Array.isArray(arr) ? (arr as AiAnalysisRecord[]) : [];
  } catch {
    return [];
  }
}

export function writeAiRecords(
  user: string | undefined,
  records: AiAnalysisRecord[],
) {
  if (typeof localStorage === 'undefined') return;
  try {
    localStorage.setItem(AI_RECORD_KEY(user), JSON.stringify(records));
  } catch {
    // 分析结果可能较大（含 JD 全文），超出配额时静默忽略
  }
}
