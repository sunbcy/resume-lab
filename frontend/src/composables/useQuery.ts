import { reactive } from 'vue';

export interface QueryState {
  user: string;
  branch: string;
  template: string;
  /** mode=edit 进入编辑模式，默认只读 */
  mode: string;
  lang: string;
  /** 首页示例简历 ID（ai / battery / growth / ic / medical） */
  sample: string;
}

function parseSearch(search: string): Record<string, string> {
  const params = new URLSearchParams(search);
  const result: Record<string, string> = {};
  params.forEach((value, key) => {
    result[key] = value;
  });
  return result;
}

/** 解析并响应式保存 URL query（user / branch / template / mode / lang / sample） */
/** 显式传 user 时才会拉取 GitHub；留空则展示内置示例模板 */
export const DEFAULT_USER = '';

export function useQuery() {
  const search = typeof window !== 'undefined' ? window.location.search : '';
  const raw = parseSearch(search);

  const query = reactive<QueryState>({
    user: raw.user ?? DEFAULT_USER,
    branch: raw.branch ?? 'master',
    template: raw.template ?? '',
    mode: raw.mode ?? '',
    lang: raw.lang ?? 'zh_CN',
    sample: raw.sample ?? 'ai',
  });

  return { query, raw };
}
