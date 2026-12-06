import { computed, ref } from 'vue';
import type {
  ListModuleKey,
  ModuleKey,
  ResumeConfig,
  ResumeVersion,
  ThemeConfig,
} from '@/types/resume';
import { DEFAULT_THEME } from '@/config/defaultResume';
import { DEFAULT_SAMPLE_ID, SAMPLE_RESUMES, findSample } from '@/config/sampleResumes';
import { DEFAULT_TEMPLATE } from '@/config/templates';
import { getDefaultTitleNameMap } from '@/config/titles';
import { customAssign, omitLocales } from '@/utils/customAssign';
import {
  readLocalConfig,
  writeLocalConfig,
  readVersions,
  writeVersions,
  readHistoryOpen,
  writeHistoryOpen,
  readSidePanel,
  writeSidePanel,
  readTemplate,
  writeTemplate,
  readAiRecords,
  writeAiRecords,
} from '@/utils/storage';
import type { SidePanel } from '@/utils/storage';
import { throttle } from '@/utils/throttle';
import { applyRewrites } from '@/utils/aiPath';
import type {
  AiAnalysisRecord,
  AiRewrite,
  AiReviewResult,
  AiSection,
} from '@/api/ai';
import { fetchRemoteResume } from '@/api/resume';
import { useI18n } from './useI18n';
import { useQuery } from './useQuery';
import { useToast } from './useToast';

/**
 * 简历全局状态（模块级单例，任意组件调用共享同一份状态）
 * 这是 Composition API 的核心：把「数据 + 行为」聚合在一个 composable 里
 */
const { lang, t, setLang } = useI18n();
const { query, raw } = useQuery();
const toast = useToast();

const config = ref<ResumeConfig>({});
/** 含 locales 的原始数据，导出时需要 */
const originalConfig = ref<ResumeConfig | null>(null);
const theme = ref<ThemeConfig>({ ...DEFAULT_THEME });
const template = ref<string>(DEFAULT_TEMPLATE);
/** 当前展示的示例模板 ID（可由 URL ?sample= 或顶部切换器改变） */
const sampleId = ref<string>(DEFAULT_SAMPLE_ID);
const mode = ref<'view' | 'edit'>('view');
const loading = ref(true);
const loadError = ref(false);

/** URL query 只在首次加载时消费，之后以用户交互（切模式 / 切语言）为准 */
let initialized = false;

/** 同步参数到地址栏（不触发路由跳转），保证刷新后状态一致；传 null 表示删除该参数 */
function syncUrl(patch: Record<string, string | null>) {
  if (typeof window === 'undefined') return;
  const url = new URL(window.location.href);
  Object.entries(patch).forEach(([key, value]) => {
    if (value === null) url.searchParams.delete(key);
    else url.searchParams.set(key, value);
  });
  window.history.replaceState({}, '', url.toString());
}

/** 用户导入/编辑了自有数据：清除示例标记，刷新后应继续展示该数据而非内置示例 */
function clearSampleMark() {
  if (raw.sample) {
    delete raw.sample;
    query.sample = '';
    syncUrl({ sample: null });
  }
}

/** 补全默认模块标题 */
function withDefaultTitles(c: ResumeConfig): ResumeConfig {
  return {
    ...c,
    titleNameMap: {
      ...getDefaultTitleNameMap(t),
      ...(c.titleNameMap ?? {}),
    },
  };
}

const persist = throttle(() => {
  writeLocalConfig(query.user, config.value);
  toast.success(t('已缓存在本地'));
}, 5000);

function apply(next: ResumeConfig) {
  config.value = withDefaultTitles(next);
}

function applyRaw(raw: ResumeConfig) {
  originalConfig.value = raw;
  apply(omitLocales(customAssign({}, raw, raw?.locales?.[lang.value])));
}

/**
 * 规范化配置用于内容对比：只保留简历业务字段，忽略 titleNameMap / locales 等非内容差异。
 */
function normalizeForCompare(c: ResumeConfig): string {
  const merged = omitLocales(customAssign({}, c, c?.locales?.[lang.value]));
  const { titleNameMap: _t, ...rest } = merged as ResumeConfig & { titleNameMap?: unknown };
  // 数组元素中可能带 UI 用的 dataIndex，同样剔除，避免纯渲染字段误判为“已改动”
  const stripIndex = (obj: unknown): unknown => {
    if (Array.isArray(obj)) return obj.map(stripIndex);
    if (obj && typeof obj === 'object') {
      const out: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(obj)) {
        if (k === 'dataIndex') continue;
        out[k] = stripIndex(v);
      }
      return out;
    }
    return obj;
  };
  return JSON.stringify(stripIndex(rest));
}

/**
 * 当前简历内容是否已被用户改动（相对当前示例模板原始数据）。
 * 用于切换示例前判断是否需要确认 + 自动备份，避免用户自定义数据被覆盖。
 */
function isSampleDataModified(): boolean {
  const sample = findSample(sampleId.value);
  return normalizeForCompare(config.value) !== normalizeForCompare(sample.data);
}

async function load() {
  loading.value = true;
  loadError.value = false;

  if (!initialized) {
    initialized = true;
    if (query.lang) setLang(query.lang);
    if (query.sample) sampleId.value = findSample(query.sample).id;
    // 模板优先级：URL 显式指定 > 用户持久化选择 > 示例自带风格 > 默认
    template.value = query.template || readTemplate(query.user) || findSample(sampleId.value).template;
    mode.value = query.mode === 'edit' ? 'edit' : 'view';
  }

  const params = { user: query.user, branch: query.branch, lang: lang.value };

  // 本地缓存优先：用户导入/编辑过的数据，刷新后必须继续展示，不能被示例或远程覆盖
  // 例外：URL 显式带 ?sample= 时，用户明确要切换到某个示例，才让示例优先
  const local = readLocalConfig(query.user);
  if (local && !raw.sample) {
    apply(local);
    loading.value = false;
    return;
  }

  if (!query.user || raw.sample) {
    // 首页无 user，或显式指定示例：展示内置行业示例模板
    applyRaw(findSample(sampleId.value).data);
    loading.value = false;
    return;
  }

  try {
    const { raw: remote } = await fetchRemoteResume(params);
    applyRaw(remote);
    toast.success(t('已从远程加载'));
  } catch {
    // 远程拉取失败：回退到当前示例模板，避免只读模式直接报错
    applyRaw(findSample(sampleId.value).data);
    toast.info(t('未能加载远程简历，已使用示例模板'));
  } finally {
    loading.value = false;
  }
}

/** 更新整体配置 */
function updateConfig(patch: Partial<ResumeConfig>) {
  apply({ ...config.value, ...patch });
  persist();
}

/** 更新单个模块（对象型：avatar / profile / aboutme） */
function updateModule(key: ModuleKey, value: unknown) {
  updateConfig({ [key]: value } as Partial<ResumeConfig>);
}

/** 更新模块标题 */
function updateTitleNameMap(key: string, name: string) {
  updateConfig({
    titleNameMap: { ...(config.value.titleNameMap ?? {}), [key]: name },
  });
}

function getList(key: ListModuleKey): Record<string, unknown>[] {
  return ((config.value[key] as unknown[]) ?? []) as Record<string, unknown>[];
}

function setList(key: ListModuleKey, list: Record<string, unknown>[]) {
  updateConfig({ [key]: list } as unknown as Partial<ResumeConfig>);
}

function addListItem(key: ListModuleKey, item: Record<string, unknown>) {
  setList(key, [...getList(key), item]);
}

function updateListItem(
  key: ListModuleKey,
  index: number,
  item: Record<string, unknown>,
) {
  const list = [...getList(key)];
  list[index] = { ...list[index], ...item };
  setList(key, list);
}

function removeListItem(key: ListModuleKey, index: number) {
  const list = [...getList(key)];
  list.splice(index, 1);
  setList(key, list);
}

function moveListItem(key: ListModuleKey, from: number, to: number) {
  const list = [...getList(key)];
  if (from < 0 || to < 0 || from >= list.length || to >= list.length) return;
  const [moved] = list.splice(from, 1);
  list.splice(to, 0, moved);
  setList(key, list);
}

/** 主题 */
function setTheme(patch: Partial<ThemeConfig>) {
  theme.value = { ...theme.value, ...patch };
}

function setTemplate(next: string) {
  template.value = next;
  // 同步 URL 与本地存储：刷新后必须保持用户选中的模板，而非回退到示例自带模板
  query.template = next;
  syncUrl({ template: next });
  writeTemplate(query.user, next);
}

/** 切换首页示例简历：重置内容并覆盖本地缓存，防止编辑模式读回旧简历 */
function applySample(nextId: string) {
  const sample = findSample(nextId);

  // 当前简历若已被用户改动，切换示例会覆盖内容：先确认，确认后自动备份为历史版本
  if (isSampleDataModified()) {
    const confirmed = window.confirm(
      t('当前简历已修改，切换示例会覆盖现有内容。确定继续吗？继续前会自动保存为一个历史版本。'),
    );
    if (!confirmed) return;
    saveVersion(`${t('切换示例前自动备份')} ${formatTs(Date.now())}`);
  }

  sampleId.value = sample.id;
  query.sample = sample.id;
  // 切换示例时同步切到该示例演示的模板，让 5 份示例呈现不同布局风格
  template.value = sample.template;
  query.template = sample.template;
  syncUrl({ sample: sample.id, template: sample.template });
  writeTemplate(query.user, sample.template);
  applyRaw(sample.data);
  writeLocalConfig(query.user, config.value);
  loadError.value = false;
  loading.value = false;
  toast.success(t('已切换示例模板'));
}

function setMode(next: 'view' | 'edit') {
  mode.value = next;
  query.mode = next === 'edit' ? 'edit' : 'view';
  syncUrl({ mode: query.mode });

  if (next !== 'edit') return;

  const local = readLocalConfig(query.user);
  if (local) {
    apply(local);
    loadError.value = false;
    loading.value = false;
    return;
  }
  loadError.value = false;
  load();
}

function setLanguage(next: string) {
  setLang(next);
  query.lang = next;
  syncUrl({ lang: next });
  load();
}

/** 导出完整 JSON（含 theme 与 locales 回填） */
function exportJson(): string {
  let full: ResumeConfig = config.value;
  if (lang.value !== 'zh_CN') {
    full = customAssign({}, originalConfig.value ?? {}, {
      locales: { [lang.value]: omitLocales(config.value) },
    });
  }
  return JSON.stringify({ ...omitLocales(full), theme: theme.value }, null, 2);
}

/** 导入 JSON */
function importJson(text: string) {
  const parsed = JSON.parse(text) as ResumeConfig & { theme?: ThemeConfig };
  if (parsed.theme) {
    theme.value = { ...theme.value, ...parsed.theme };
  }
  applyRaw(omitLocales(parsed));
  clearSampleMark();
  // 导入是关键操作：立即落盘，不经过 persist 的 5s 节流，避免导入后立刻刷新丢失
  writeLocalConfig(query.user, config.value);
}

/**
 * 一键清空简历内容（用于从零重写）。
 * 保留：模块结构、自定义模块标题、主题/模板、历史版本；
 * 清空：头像图片、个人信息、自我介绍及所有列表模块条目。
 * 立即覆盖本地缓存，避免刷新后远程旧简历重新载入。
 */
function clearContent() {
  const blank: ResumeConfig = {
    avatar: { ...(config.value.avatar ?? {}), src: undefined },
    profile: { name: '' },
    aboutme: { aboutme_desc: '' },
    educationList: [],
    workExpList: [],
    projectList: [],
    skillList: [],
    awardList: [],
    workList: [],
    titleNameMap: config.value.titleNameMap,
  };
  originalConfig.value = blank;
  apply(blank);
  writeLocalConfig(query.user, config.value);
  toast.success(t('已清空简历内容'));
}

/** 应用 AI 改写：先自动保存「改写前」版本快照，再写回配置，随时可回滚 */
function applyAiRewrites(rewrites: AiRewrite[]): number {
  const { config: next, applied } = applyRewrites(config.value, rewrites);
  if (!applied) return 0;
  loadVersions();
  saveVersion(`${t('AI 改写前备份')} ${formatTs(Date.now())}`);
  apply(next);
  persist();
  return applied;
}

const isEdit = computed(() => mode.value === 'edit');

/* ============ 左侧页签（历史版本 / AI 分析记录，互斥） ============ */
// 默认收起；只有用户显式打开过才记住展开状态
const sidePanel = ref<SidePanel>(readSidePanel() ?? 'none');
function setSidePanel(next: SidePanel) {
  sidePanel.value = next;
  writeSidePanel(next);
  writeHistoryOpen(next !== 'none'); // 兼容旧偏好 key
}
/** 历史版本面板是否展开（主界面与编辑态均生效，偏好持久化，默认常驻展开） */
const historyOpen = computed(() => sidePanel.value === 'history');
const aiPanelOpen = computed(() => sidePanel.value === 'ai');
function toggleHistory() {
  setSidePanel(historyOpen.value ? 'none' : 'history');
}
function toggleAiPanel() {
  setSidePanel(aiPanelOpen.value ? 'none' : 'ai');
}

/* ============ 历史版本（localStorage，按 user 隔离） ============ */
const versions = ref<ResumeVersion[]>([]);

/** 本地时间格式化（YYYY-MM-DD HH:mm），用于版本默认名与列表展示 */
function formatTs(ts: number): string {
  const d = new Date(ts);
  const p = (n: number) => `${n}`.padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

function loadVersions() {
  versions.value = readVersions(query.user);
}

function saveVersion(name: string, note?: string) {
  // 先加载最新持久化列表：内存中的 versions 可能尚未初始化（用户没展开过历史面板），
  // 否则 [snapshot, ...versions.value] 会用空数组覆盖掉 localStorage 里已有的历史版本
  loadVersions();
  const snapshot: ResumeVersion = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    createdAt: Date.now(),
    name: name.trim() || `版本 ${formatTs(Date.now())}`,
    note: note?.trim() || undefined,
    pinned: false,
    template: template.value,
    theme: JSON.parse(JSON.stringify(theme.value)),
    config: JSON.parse(JSON.stringify(config.value)),
  };
  // 置顶的永远保留；其余按上限裁剪，避免 localStorage 膨胀
  const MAX = 100;
  const merged = [snapshot, ...versions.value];
  const pinned = merged.filter(v => v.pinned);
  const unpinned = merged.filter(v => !v.pinned).slice(0, MAX);
  versions.value = [...pinned, ...unpinned];
  writeVersions(query.user, versions.value);
  toast.success(t('已保存版本'));
}

/** 非破坏性恢复：把某版本载入当前继续编辑，历史不丢（恢复后立即落盘，刷新不丢） */
function restoreVersion(id: string) {
  const v = versions.value.find(x => x.id === id);
  if (!v) return;
  template.value = v.template;
  query.template = v.template;
  syncUrl({ template: v.template });
  writeTemplate(query.user, v.template);
  theme.value = JSON.parse(JSON.stringify(v.theme));
  apply(v.config);
  clearSampleMark();
  writeLocalConfig(query.user, config.value);
  toast.success(`${t('已恢复到该版本')}：${v.name}`);
}

function deleteVersion(id: string) {
  versions.value = versions.value.filter(v => v.id !== id);
  writeVersions(query.user, versions.value);
  toast.success(t('已删除版本'));
}

function togglePin(id: string) {
  const v = versions.value.find(x => x.id === id);
  if (!v) return;
  v.pinned = !v.pinned;
  versions.value = [...versions.value].sort(
    (a, b) => (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0) || b.createdAt - a.createdAt,
  );
  writeVersions(query.user, versions.value);
}

/* ============ AI 分析记录（分析完成即自动存档，按 user 隔离） ============ */
const aiRecords = ref<AiAnalysisRecord[]>([]);
const aiDrawerOpen = ref(false);
/** 从左侧记录列表点「查看」时，待抽屉载入的记录 */
const pendingAiRecord = ref<AiAnalysisRecord | null>(null);

type AiRecordInput = {
  jd: string;
  goal: string;
  industry: string;
  city: string;
  window: string;
  lang: string;
  sections: AiSection[];
};

function loadAiRecords() {
  aiRecords.value = readAiRecords(query.user);
}

function saveAiRecord(
  input: AiRecordInput,
  result: AiReviewResult,
  configSnapshot: ResumeConfig,
): AiAnalysisRecord {
  loadAiRecords();
  const now = Date.now();
  const record: AiAnalysisRecord = {
    id: `${now}-${Math.random().toString(36).slice(2, 8)}`,
    createdAt: now,
    name: `${t('AI 分析')} ${formatTs(now)}`,
    input: { ...input },
    result: JSON.parse(JSON.stringify(result)),
    configSnapshot: JSON.parse(JSON.stringify(configSnapshot)),
    appliedIds: [],
  };
  // 置顶的永远保留；其余按上限裁剪，避免 localStorage 膨胀
  const MAX = 50;
  const merged = [record, ...aiRecords.value];
  const pinned = merged.filter(r => r.pinned);
  const unpinned = merged.filter(r => !r.pinned).slice(0, MAX);
  aiRecords.value = [...pinned, ...unpinned];
  writeAiRecords(query.user, aiRecords.value);
  return record;
}

function deleteAiRecord(id: string) {
  aiRecords.value = aiRecords.value.filter(r => r.id !== id);
  writeAiRecords(query.user, aiRecords.value);
  toast.success(t('已删除记录'));
}

function toggleAiRecordPin(id: string) {
  const r = aiRecords.value.find(x => x.id === id);
  if (!r) return;
  r.pinned = !r.pinned;
  aiRecords.value = [...aiRecords.value].sort(
    (a, b) => (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0) || b.createdAt - a.createdAt,
  );
  writeAiRecords(query.user, aiRecords.value);
}

/** 回写已应用的改写 id，并保存「应用后」的简历快照 */
function updateAiRecordApplied(
  id: string,
  appliedIds: string[],
  appliedConfig?: ResumeConfig,
) {
  loadAiRecords();
  const r = aiRecords.value.find(x => x.id === id);
  if (!r) return;
  r.appliedIds = [...appliedIds];
  if (appliedConfig) {
    r.appliedConfigSnapshot = JSON.parse(JSON.stringify(appliedConfig));
  }
  writeAiRecords(query.user, aiRecords.value);
}

/** 恢复「分析时（应用改写前）」的简历到编辑区（恢复前自动备份当前内容） */
function restoreAiRecord(id: string) {
  const r = aiRecords.value.find(x => x.id === id);
  if (!r) return;
  loadVersions();
  saveVersion(`${t('恢复 AI 记录前备份')} ${formatTs(Date.now())}`);
  apply(JSON.parse(JSON.stringify(r.configSnapshot)));
  clearSampleMark();
  writeLocalConfig(query.user, config.value);
  toast.success(t('已恢复分析前的简历'));
}

/** 恢复「应用改写后」的简历（仅当记录保存了该快照） */
function restoreAiRecordApplied(id: string): boolean {
  const r = aiRecords.value.find(x => x.id === id);
  if (!r) return false;
  const target = r.appliedConfigSnapshot;
  if (!target) {
    toast.warn(t('该记录尚未保存应用后快照，请先点「存应用后版本」生成快照'));
    return false;
  }
  loadVersions();
  saveVersion(`${t('恢复应用后版本前备份')} ${formatTs(Date.now())}`);
  apply(JSON.parse(JSON.stringify(target)));
  clearSampleMark();
  writeLocalConfig(query.user, config.value);
  toast.success(t('已恢复应用后的简历'));
  return true;
}

/**
 * 把该记录对应的简历另存进「历史版本」。
 * 已应用过改写 → 存「应用后」快照；未应用 → 存「分析时」快照。
 * 老记录缺 appliedConfigSnapshot 时退化为当前编辑区内容，并在 note 中说明。
 */
function saveAiRecordAsVersion(id: string) {
  const r = aiRecords.value.find(x => x.id === id);
  if (!r) return;
  loadVersions();
  const hasApplied = r.appliedIds.length > 0;
  const legacy = hasApplied && !r.appliedConfigSnapshot;
  const targetConfig = hasApplied
    ? (r.appliedConfigSnapshot ?? config.value)
    : r.configSnapshot;
  const stateLabel = hasApplied ? t('应用后') : t('分析时');
  const note = legacy
    ? t('旧记录未保存应用后快照，已另存当前编辑区内容')
    : hasApplied
      ? t('由 AI 分析记录另存（应用改写后）')
      : t('由 AI 分析记录另存（分析时，未应用改写）');
  const snapshot: ResumeVersion = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    createdAt: Date.now(),
    name: `${r.name} · ${stateLabel}${hasApplied ? ` (${r.appliedIds.length} ${t('项')})` : ''}`,
    note,
    pinned: false,
    template: template.value,
    theme: JSON.parse(JSON.stringify(theme.value)),
    config: JSON.parse(JSON.stringify(targetConfig)),
  };
  versions.value = [snapshot, ...versions.value].slice(0, 100);
  writeVersions(query.user, versions.value);

  // 自愈老记录：补写应用后快照，之后「恢复应用后」也能用于这条记录
  if (legacy) {
    loadAiRecords();
    const current = aiRecords.value.find(x => x.id === id);
    if (current) {
      current.appliedConfigSnapshot = JSON.parse(JSON.stringify(config.value));
      writeAiRecords(query.user, aiRecords.value);
    }
  }
  toast.success(`${t('已存为历史版本')}：${stateLabel}`);
}

function openAiDrawer(record?: AiAnalysisRecord | null) {
  if (record) pendingAiRecord.value = record;
  aiDrawerOpen.value = true;
}
function closeAiDrawer() {
  aiDrawerOpen.value = false;
}
function consumePendingAiRecord() {
  pendingAiRecord.value = null;
}

/** P2 云端同步：把拉取到的快照应用到本地状态与缓存 */
function applyRemoteSync(bundle: {
  config?: ResumeConfig;
  versions?: ResumeVersion[];
  aiRecords?: AiAnalysisRecord[];
}) {
  if (bundle.config) {
    originalConfig.value = bundle.config;
    apply(bundle.config);
    writeLocalConfig(query.user, config.value);
  }
  if (bundle.versions) {
    versions.value = bundle.versions;
    writeVersions(query.user, versions.value);
  }
  if (bundle.aiRecords) {
    aiRecords.value = bundle.aiRecords;
    writeAiRecords(query.user, aiRecords.value);
  }
}

export function useResumeStore() {
  return {
    /** state */
    config,
    originalConfig,
    theme,
    template,
    sampleId,
    samples: SAMPLE_RESUMES,
    mode,
    loading,
    loadError,
    query,
    isEdit,
    /** actions */
    load,
    updateConfig,
    updateModule,
    updateTitleNameMap,
    getList,
    addListItem,
    updateListItem,
    removeListItem,
    moveListItem,
    setTheme,
    setTemplate,
    applySample,
    setSidePanel,
    setMode,
    setLanguage,
    exportJson,
    importJson,
    clearContent,
    applyAiRewrites,
    versions,
    loadVersions,
    saveVersion,
    restoreVersion,
    deleteVersion,
    togglePin,
    historyOpen,
    toggleHistory,
    aiPanelOpen,
    toggleAiPanel,
    aiRecords,
    loadAiRecords,
    saveAiRecord,
    deleteAiRecord,
    toggleAiRecordPin,
    updateAiRecordApplied,
    restoreAiRecord,
    restoreAiRecordApplied,
    saveAiRecordAsVersion,
    aiDrawerOpen,
    pendingAiRecord,
    openAiDrawer,
    closeAiDrawer,
    consumePendingAiRecord,
    applyRemoteSync,
  };
}
