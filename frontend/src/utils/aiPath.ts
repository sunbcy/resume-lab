import type { ResumeConfig } from '@/types/resume';
import type { AiRewrite } from '@/api/ai';

/**
 * 字段路径语法：profile.positionTitle / workExpList[0].work_desc
 * 后端已做字段白名单校验，这里只负责安全读写，不新增/删除条目。
 */
const PATH_RE = /^([A-Za-z]+)(?:\[(\d+)\])?\.([A-Za-z_]+)$/;

type Target =
  | { ok: false }
  | { ok: true; holder: Record<string, unknown>; field: string };

function resolve(config: ResumeConfig, path: string): Target {
  const matched = PATH_RE.exec(path);
  if (!matched) return { ok: false };
  const [, key, index, field] = matched;
  const root = config as unknown as Record<string, unknown>;

  if (index !== undefined) {
    const list = root[key];
    if (!Array.isArray(list)) return { ok: false };
    const item = list[Number(index)];
    if (!item || typeof item !== 'object') return { ok: false };
    return { ok: true, holder: item as Record<string, unknown>, field };
  }

  const obj = root[key];
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) return { ok: false };
  return { ok: true, holder: obj as Record<string, unknown>, field };
}

/** 读取字段当前的字符串值；不存在或非字符串返回 null */
export function getValueByPath(
  config: ResumeConfig,
  path: string,
): string | null {
  const target = resolve(config, path);
  if (!target.ok) return null;
  const value = target.holder[target.field];
  return typeof value === 'string' ? value : null;
}

/**
 * 应用改写建议：逐条校验 before 与当前值一致（避免覆盖用户在分析期间的新编辑），
 * 返回新配置对象，不修改入参。
 */
export function applyRewrites(config: ResumeConfig, rewrites: AiRewrite[]) {
  const next = JSON.parse(JSON.stringify(config)) as ResumeConfig;
  let applied = 0;
  let skipped = 0;

  for (const item of rewrites) {
    const current = getValueByPath(next, item.path);
    const target = resolve(next, item.path);
    if (current === null || current !== item.before || !target.ok) {
      skipped += 1;
      continue;
    }
    target.holder[target.field] = item.after;
    applied += 1;
  }

  return { config: next, applied, skipped };
}
