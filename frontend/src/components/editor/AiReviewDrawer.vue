<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { useResumeStore } from '@/composables/useResumeStore';
import { useI18n } from '@/composables/useI18n';
import { useToast } from '@/composables/useToast';
import { fetchAiStatus, reviewResume, fetchQuota, getDeviceId } from '@/api/ai';
import type { AiRewrite, AiReviewResult, AiSection, AiStatus, QuotaInfo } from '@/api/ai';
import { getValueByPath } from '@/utils/aiPath';
import BaseDrawer from '../ui/BaseDrawer.vue';
import Icon from '../Icon.vue';

defineProps<{ visible: boolean }>();
const emit = defineEmits<{ close: [] }>();

const store = useResumeStore();
const { t, lang } = useI18n();
const toast = useToast();

const status = ref<AiStatus | null>(null);
const quota = ref<QuotaInfo | null>(null);
const deviceId = getDeviceId();
const jd = ref('');
const goal = ref('');
const industry = ref('');
const city = ref('');
const timeWindow = ref('近6个月');
const sections = ref<Record<AiSection, boolean>>({
  polish: true,
  glossary: true,
  plan: true,
});

const loading = ref(false);
const controller = ref<AbortController | null>(null);
const error = ref('');
const result = ref<AiReviewResult | null>(null);
const selected = ref<Record<string, boolean>>({});
const appliedIds = ref<Record<string, boolean>>({});
/** 当前结果对应的存档 id / 时间，用于回写应用进度与状态展示 */
const currentRecordId = ref<string | null>(null);
const savedAt = ref<number | null>(null);

async function refreshQuota() {
  quota.value = await fetchQuota(deviceId);
}

onMounted(async () => {
  const [s, q] = await Promise.all([fetchAiStatus(), fetchQuota(deviceId)]);
  status.value = s;
  quota.value = q;
  window.addEventListener('resume-auth-changed', refreshQuota);
});

onUnmounted(() => {
  window.removeEventListener('resume-auth-changed', refreshQuota);
});

function formatTs(ts: number | null | undefined): string {
  if (!ts) return '—';
  const d = new Date(ts);
  const p = (n: number) => `${n}`.padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

function formatSavedAt(ts: number): string {
  const d = new Date(ts);
  const p = (n: number) => `${n}`.padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

/** 左侧「AI 分析记录」点「查看并应用改写」时，载入那次存档 */
watch(
  () => store.pendingAiRecord.value,
  record => {
    if (!record) return;
    currentRecordId.value = record.id;
    savedAt.value = record.createdAt;
    result.value = JSON.parse(JSON.stringify(record.result)) as AiReviewResult;
    jd.value = record.input.jd;
    goal.value = record.input.goal;
    industry.value = record.input.industry;
    city.value = record.input.city;
    timeWindow.value = record.input.window;
    sections.value = {
      polish: record.input.sections.includes('polish'),
      glossary: record.input.sections.includes('glossary'),
      plan: record.input.sections.includes('plan'),
    };
    const applied: Record<string, boolean> = {};
    record.appliedIds.forEach(id => {
      applied[id] = true;
    });
    appliedIds.value = applied;
    selected.value = Object.fromEntries(
      result.value.rewrites.filter(item => !applied[item.id]).map(item => [item.id, true]),
    );
    error.value = '';
    store.consumePendingAiRecord();
    toast.info(t('已载入历史分析记录'));
  },
  { immediate: true },
);

const sectionDefs: Array<{ key: AiSection; label: string }> = [
  { key: 'polish', label: '简历润色' },
  { key: 'glossary', label: '术语规范' },
  { key: 'plan', label: '学习计划' },
];

const isStale = (item: AiRewrite) =>
  getValueByPath(store.config.value, item.path) !== item.before;

const selectableList = computed(() =>
  (result.value?.rewrites ?? []).filter(
    item => !isStale(item) && !appliedIds.value[item.id],
  ),
);
const selectedList = computed(() =>
  selectableList.value.filter(item => selected.value[item.id]),
);

function toggleAll(checked: boolean) {
  const next = { ...selected.value };
  selectableList.value.forEach(item => {
    next[item.id] = checked;
  });
  selected.value = next;
}

/** 简历是否有实质内容（至少有一段文字字段非空） */
function resumeHasContent(): boolean {
  const c = store.config.value;
  if (!c || typeof c !== 'object') return false;
  const fields = [
    c.profile?.name,
    c.profile?.positionTitle,
    c.aboutme?.aboutme_desc,
    ...(c.workExpList ?? []).flatMap(w => [w.company_name, w.work_desc]),
    ...(c.projectList ?? []).flatMap(p => [p.project_name, p.project_desc, p.project_content]),
    ...(c.educationList ?? []).map(e => e.school),
    ...(c.skillList ?? []).map(s => s.skill_name),
  ];
  return fields.some(f => typeof f === 'string' && f.trim().length > 0);
}

async function doReview() {
  // 只要有简历内容即可分析；JD / 行业 / 城市 / 目标岗位都是可选上下文，
  // 缺省时后端会从简历自身信息推断，学习计划按岗位通用要求生成。
  if (!resumeHasContent()) {
    toast.warn(t('请先填写本人简历内容，再开始分析'));
    return;
  }
  const activeSections = (Object.keys(sections.value) as AiSection[]).filter(
    key => sections.value[key],
  );
  if (!activeSections.length) {
    toast.warn(t('请至少选择一项分析能力'));
    return;
  }
  error.value = '';
  loading.value = true;
  controller.value = new AbortController();
  try {
    const data = await reviewResume(
      {
        config: store.config.value,
        jd: jd.value,
        goal: goal.value,
        industry: industry.value,
        city: city.value,
        window: timeWindow.value,
        lang: lang.value,
        sections: activeSections,
      },
      controller.value.signal,
      deviceId,
    );
    result.value = data;
    if (data.quota) quota.value = data.quota;
    appliedIds.value = {};
    selected.value = Object.fromEntries(
      data.rewrites.map(item => [item.id, true]),
    );
    // 分析完成即自动存档（含当次输入、完整结果、简历快照），无需手动保存
    const record = store.saveAiRecord(
      {
        jd: jd.value,
        goal: goal.value,
        industry: industry.value,
        city: city.value,
        window: timeWindow.value,
        lang: lang.value,
        sections: activeSections,
      },
      data,
      store.config.value,
    );
    currentRecordId.value = record.id;
    savedAt.value = record.createdAt;
    toast.success(t('分析结果已自动保存'));
    if (!data.rewrites.length) toast.info(t('未生成改写建议'));
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      toast.info(t('已取消分析'));
    } else {
      error.value = err instanceof Error ? err.message : String(err);
      // 额度耗尽 / 限速时刷新额度，使额度条与提示同步
      quota.value = await fetchQuota(deviceId);
    }
  } finally {
    loading.value = false;
    controller.value = null;
  }
}

function cancelReview() {
  controller.value?.abort();
}

function doApply() {
  if (!selectedList.value.length) {
    toast.warn(t('请先勾选要应用的改写'));
    return;
  }
  const count = store.applyAiRewrites(selectedList.value);
  if (!count) {
    toast.warn(t('请先勾选要应用的改写'));
    return;
  }
  selectedList.value.forEach(item => {
    appliedIds.value[item.id] = true;
    selected.value[item.id] = false;
  });
  if (currentRecordId.value) {
    store.updateAiRecordApplied(
      currentRecordId.value,
      Object.keys(appliedIds.value).filter(id => appliedIds.value[id]),
      store.config.value,
    );
  }
  toast.success(t('已应用并保存改写前版本'));
}

function exportMarkdown() {
  const data = result.value;
  if (!data) return;
  const lines: string[] = [
    '# AI 简历分析',
    '',
    `- 目标岗位：${goal.value || '未填写'}`,
    `- 行业 / 城市 / 时间窗：${[industry.value, city.value, timeWindow.value].filter(Boolean).join(' / ') || '未填写'}`,
    '',
    '## 整体评价',
    data.summary || '（无）',
    '',
  ];
  if (data.industryNotes.length) {
    lines.push('## 行业情报', ...data.industryNotes.map(x => `- ${x}`), '');
  }
  if (data.sources.length) {
    lines.push('## 参考来源', ...data.sources.map(x => `- [${x.title}](${x.url})`), '');
  }
  if (data.issues.length) {
    lines.push(
      '## 问题清单',
      ...data.issues.map(x => `- [${x.severity}] ${x.message}${x.path ? ` (${x.path})` : ''}`),
      '',
    );
  }
  if (data.rewrites.length) {
    lines.push(
      '## 改写建议',
      ...data.rewrites.flatMap(x => [
        `### ${x.path}（${appliedIds.value[x.id] ? '已应用' : '未应用'}）`,
        `- 理由：${x.reason}`,
        '- 原文：',
        '```', x.before, '```',
        '- 建议：',
        '```', x.after, '```',
        '',
      ]),
    );
  }
  if (data.glossary.length) {
    lines.push(
      '## 术语规范',
      '| 原文 | 建议 | 理由 |', '| --- | --- | --- |',
      ...data.glossary.map(x => `| ${x.from} | ${x.to} | ${x.reason} |`),
      '',
    );
  }
  if (data.plan?.stages?.length || data.plan?.gapMatrix?.length) {
    lines.push('## 学习计划 / 专项提升', '');
    if (data.plan.target) lines.push(`目标岗位：${data.plan.target}`, '');
    if (data.plan.gapMatrix?.length) {
      lines.push(
        '### 能力差距',
        '| 能力项 | JD 要求 | 简历现状 | 缺口 |', '| --- | --- | --- | --- |',
        ...data.plan.gapMatrix.map(x => `| ${x.skill} | ${x.required} | ${x.current} | ${x.gap} |`),
        '',
      );
    }
    data.plan.stages?.forEach(stage => {
      lines.push(
        `### ${stage.period} · ${stage.focus}`,
        ...stage.items.map(x => `- ${x}`),
        `- 可验收产出：${stage.deliverable}`,
        '',
      );
    });
    if (data.plan.resources?.length) {
      lines.push('### 推荐资源', ...data.plan.resources.map(x => `- ${x}`), '');
    }
  }
  const blob = new Blob([lines.join('\n')], {
    type: 'text/markdown;charset=utf-8',
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'resume-ai-review.md';
  link.click();
  URL.revokeObjectURL(url);
}

const severityClass = (severity: string) =>
  severity === 'high'
    ? 'bg-red-50 text-red-600'
    : severity === 'medium'
      ? 'bg-amber-50 text-amber-600'
      : 'bg-gray-100 text-gray-500';
</script>

<template>
  <BaseDrawer :visible="visible" :width="620" @close="emit('close')">
    <template #title>
      <span class="flex items-center gap-1.5">
        <Icon name="sparkles" size="18" class="text-brand" />
        {{ t('AI 分析简历') }}
      </span>
    </template>

    <!-- 服务状态 -->
    <div
      v-if="!status"
      class="mb-3 rounded border border-amber-200 bg-amber-50 p-3 text-[12px] leading-5 text-amber-700"
    >
      {{ t('后端未就绪') }}：{{ t('无法连接后端 /api/ai/status，请先启动后端服务。') }}
    </div>
    <div
      v-else-if="!status.configured"
      class="mb-3 rounded border border-amber-200 bg-amber-50 p-3 text-[12px] leading-5 text-amber-700"
    >
      <div class="font-medium">{{ t('未配置 AI 服务') }}</div>
      {{ t('请在 backend/.env 中设置 AI_API_KEY、AI_BASE_URL、AI_MODEL 后重启后端，或设置同名环境变量。') }}
    </div>
    <div v-else class="mb-3 flex flex-wrap items-center gap-2 text-[12px] text-gray-500">
      <span class="rounded bg-green-50 px-2 py-1 text-green-700">{{ status.model }}</span>
      <span class="rounded bg-gray-100 px-2 py-1">{{ t('实时检索') }}: {{ status.search }}</span>
    </div>

    <!-- 额度条 -->
    <div
      v-if="quota"
      class="mb-3 rounded border border-gray-200 bg-gray-50 px-3 py-2 text-[12px] leading-5 text-gray-600"
    >
      <template v-if="quota.unlimited">
        {{ t('本地开发模式：未接入云端计费，不限制分析次数') }}
      </template>
      <template v-else-if="quota.tier === 'paid'">
        {{ t('通行证生效中') }} · {{ t('剩余') }} {{ quota.passRemaining }} {{ t('次') }}
        · {{ t('到期') }} {{ formatTs(quota.passExpiresAt) }}
      </template>
      <template v-else>
        {{ t('免费额度') }}：{{ t('今日剩余') }} {{ quota.freeRemaining }} / {{ quota.freeLimit }} {{ t('次') }}
        <span v-if="quota.freeRemaining === 0" class="text-amber-600">{{ t('已用完，开通 24 小时通行证后继续使用') }}</span>
      </template>
    </div>

    <!-- 输入区 -->
    <div class="rounded-lg border border-gray-200 p-3">
      <label class="mb-1 block text-[13px] font-medium text-gray-700">{{ t('招聘 JD') }}</label>
      <textarea
        v-model="jd"
        rows="4"
        :placeholder="t('粘贴目标岗位的招聘 JD（可选，用于能力对齐与差距分析）')"
        class="mb-3 w-full resize-y rounded border border-gray-300 px-2 py-1.5 text-[13px] outline-none focus:border-brand"
      />

      <label class="mb-1 block text-[13px] font-medium text-gray-700">{{ t('目标岗位 / 诉求') }}</label>
      <input
        v-model="goal"
        :placeholder="t('如：游戏客户端开发工程师')"
        class="mb-3 w-full rounded border border-gray-300 px-2 py-1.5 text-[13px] outline-none focus:border-brand"
      />

      <div class="mb-3 grid grid-cols-3 gap-2">
        <div>
          <label class="mb-1 block text-[12px] text-gray-600">{{ t('行业') }}</label>
          <input v-model="industry" :placeholder="t('如：游戏')" class="w-full rounded border border-gray-300 px-2 py-1.5 text-[13px] outline-none focus:border-brand" />
        </div>
        <div>
          <label class="mb-1 block text-[12px] text-gray-600">{{ t('城市') }}</label>
          <input v-model="city" :placeholder="t('如：深圳')" class="w-full rounded border border-gray-300 px-2 py-1.5 text-[13px] outline-none focus:border-brand" />
        </div>
        <div>
          <label class="mb-1 block text-[12px] text-gray-600">{{ t('时间窗') }}</label>
          <input v-model="timeWindow" class="w-full rounded border border-gray-300 px-2 py-1.5 text-[13px] outline-none focus:border-brand" />
        </div>
      </div>

      <div class="mb-3 flex flex-wrap items-center gap-3">
        <span class="text-[13px] font-medium text-gray-700">{{ t('分析能力') }}</span>
        <label v-for="item in sectionDefs" :key="item.key" class="flex cursor-pointer items-center gap-1 text-[13px] text-gray-700">
          <input v-model="sections[item.key]" type="checkbox" class="accent-brand" />
          {{ t(item.label) }}
        </label>
      </div>

      <div class="flex gap-2">
        <button
          class="flex-1 rounded bg-brand py-2 text-[13px] text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="loading || !status?.configured"
          @click="doReview"
        >
          {{ loading ? t('分析中…') : result ? t('重新分析') : t('开始分析') }}
        </button>
        <button
          v-if="loading"
          class="rounded border border-red-300 px-3 py-2 text-[13px] text-red-600 hover:bg-red-50"
          @click="cancelReview"
        >
          {{ t('取消分析') }}
        </button>
      </div>
      <div
        v-if="loading"
        class="mt-2 rounded bg-amber-50 px-2 py-1.5 text-[11px] leading-4 text-amber-700"
      >
        {{ t('本地大模型生成较慢，一次完整分析约需 1-3 分钟，请勿关闭页面。') }}
      </div>
      <div class="mt-2 text-[11px] leading-4 text-gray-400">
        {{ t('将脱敏后（手机号/邮箱打码、不发送头像）的简历发送给配置的模型服务。') }}
        {{ t('行业信息由实时检索提供；若检索失败会自动降级为模型通用知识。') }}
      </div>
    </div>

    <div v-if="error" class="mt-3 rounded border border-red-200 bg-red-50 p-3 text-[12px] leading-5 text-red-600">
      {{ error }}
    </div>

    <!-- 结果区 -->
    <div v-if="result" class="mt-4 space-y-4">
      <div
        v-if="savedAt"
        class="flex flex-wrap items-center gap-1.5 rounded border border-green-200 bg-green-50 px-3 py-2 text-[12px] text-green-700"
      >
        <Icon name="save" size="14" />
        {{ t('本次分析已自动保存') }}
        <span>· {{ formatSavedAt(savedAt) }}</span>
        <span class="ml-auto text-[11px] opacity-70">{{ t('可在左侧「AI 分析记录」随时找回') }}</span>
      </div>

      <div
        v-for="(warning, idx) in result.warnings"
        :key="`w-${idx}`"
        class="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-[12px] text-amber-700"
      >
        {{ warning }}
      </div>

      <details
        v-if="result.rawText"
        class="rounded-lg border border-amber-200 bg-amber-50 p-3"
      >
        <summary class="cursor-pointer text-[13px] font-medium text-amber-700">
          {{ t('查看模型原始输出') }}
        </summary>
        <pre class="mt-2 max-h-[300px] overflow-auto whitespace-pre-wrap break-all text-[12px] leading-5 text-gray-700">{{ result.rawText }}</pre>
      </details>

      <section class="rounded-lg border border-gray-200 p-3">
        <h3 class="mb-1.5 text-[13px] font-medium text-gray-800">{{ t('整体评价') }}</h3>
        <p class="text-[13px] leading-6 text-gray-700">{{ result.summary || '—' }}</p>
      </section>

      <section v-if="result.industryNotes.length || result.sources.length" class="rounded-lg border border-gray-200 p-3">
        <h3 class="mb-1.5 text-[13px] font-medium text-gray-800">{{ t('行业情报') }}</h3>
        <ul class="mb-2 space-y-1 text-[13px] leading-5 text-gray-700">
          <li v-for="(note, idx) in result.industryNotes" :key="idx">· {{ note }}</li>
        </ul>
        <div v-if="result.sources.length" class="border-t border-gray-100 pt-2">
          <div class="mb-1 text-[12px] text-gray-500">{{ t('参考来源') }}</div>
          <a
            v-for="(source, idx) in result.sources"
            :key="idx"
            :href="source.url"
            target="_blank"
            rel="noopener noreferrer"
            class="block truncate text-[12px] text-brand hover:underline"
            :title="source.snippet || source.title"
          >{{ source.title || source.url }}</a>
        </div>
      </section>

      <section v-if="result.issues.length" class="rounded-lg border border-gray-200 p-3">
        <h3 class="mb-2 text-[13px] font-medium text-gray-800">{{ t('问题清单') }}</h3>
        <div v-for="(issue, idx) in result.issues" :key="idx" class="mb-2 flex gap-2 text-[12px] leading-5">
          <span class="h-fit shrink-0 rounded px-1.5 py-0.5" :class="severityClass(issue.severity)">{{ issue.severity }}</span>
          <span class="text-gray-700">{{ issue.message }}<span v-if="issue.path" class="ml-1 text-gray-400">({{ issue.path }})</span></span>
        </div>
      </section>

      <section class="rounded-lg border border-gray-200 p-3">
        <div class="mb-2 flex flex-wrap items-center gap-2">
          <h3 class="mr-auto text-[13px] font-medium text-gray-800">{{ t('改写建议') }}</h3>
          <button class="text-[12px] text-brand hover:underline" @click="toggleAll(true)">{{ t('全选') }}</button>
          <button class="text-[12px] text-gray-500 hover:underline" @click="toggleAll(false)">{{ t('全不选') }}</button>
          <span class="text-[12px] text-gray-500">{{ t('已选') }} {{ selectedList.length }}</span>
        </div>

        <div class="mb-3 flex flex-wrap items-center gap-2 border-y border-gray-100 py-2">
          <button
            class="rounded bg-brand px-3 py-1.5 text-[12px] text-white hover:opacity-90 disabled:opacity-50"
            :disabled="!selectedList.length"
            @click="doApply"
          >
            {{ t('应用选中项') }} ({{ selectedList.length }})
          </button>
          <button class="rounded border border-gray-300 px-3 py-1.5 text-[12px] text-gray-700 hover:bg-gray-50" @click="exportMarkdown">
            {{ t('导出 Markdown') }}
          </button>
          <span class="text-[11px] text-gray-400">{{ t('应用前会自动保存一份历史版本，可在左侧「历史版本」中恢复。') }}</span>
        </div>

        <div v-if="!result.rewrites.length" class="py-4 text-center text-[12px] text-gray-400">
          {{ t('暂无改写建议') }}
        </div>

        <div
          v-for="item in result.rewrites"
          :key="item.id"
          class="mb-2 rounded border p-2.5"
          :class="appliedIds[item.id] ? 'border-green-200 bg-green-50/40' : 'border-gray-200'"
        >
          <div class="mb-2 flex items-start gap-2">
            <input
              v-model="selected[item.id]"
              type="checkbox"
              class="mt-0.5 accent-brand"
              :disabled="isStale(item) || !!appliedIds[item.id]"
            />
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-1.5">
                <code class="rounded bg-gray-100 px-1 text-[11px] text-gray-600">{{ item.path }}</code>
                <span v-if="appliedIds[item.id]" class="rounded bg-green-100 px-1.5 text-[11px] text-green-700">{{ t('已应用') }}</span>
                <span v-else-if="isStale(item)" class="rounded bg-amber-100 px-1.5 text-[11px] text-amber-700">{{ t('原文已变更，跳过') }}</span>
              </div>
              <div v-if="item.reason" class="mt-1 text-[11px] text-gray-500">{{ t('改写理由') }}：{{ item.reason }}</div>
            </div>
          </div>
          <div class="space-y-1.5 text-[12px] leading-5">
            <div class="whitespace-pre-wrap rounded bg-red-50 px-2 py-1.5 text-gray-500 line-through decoration-red-300">{{ item.before }}</div>
            <div class="whitespace-pre-wrap rounded bg-green-50 px-2 py-1.5 text-gray-800">{{ item.after }}</div>
          </div>
        </div>
      </section>

      <section v-if="result.glossary.length" class="rounded-lg border border-gray-200 p-3">
        <h3 class="mb-2 text-[13px] font-medium text-gray-800">{{ t('术语规范') }}</h3>
        <div v-for="(item, idx) in result.glossary" :key="idx" class="mb-1.5 text-[12px] leading-5 text-gray-700">
          <span class="text-gray-400 line-through">{{ item.from }}</span>
          <span class="mx-1.5 text-gray-400">→</span>
          <b class="text-brand">{{ item.to }}</b>
          <span v-if="item.reason" class="ml-1.5 text-gray-500">{{ item.reason }}</span>
        </div>
      </section>

      <section v-if="result.plan?.stages?.length || result.plan?.gapMatrix?.length" class="rounded-lg border border-gray-200 p-3">
        <h3 class="mb-2 text-[13px] font-medium text-gray-800">{{ t('学习计划 / 专项提升') }}</h3>
        <div v-if="result.plan.target" class="mb-2 text-[12px] text-gray-600">{{ t('目标岗位') }}：{{ result.plan.target }}</div>

        <div v-if="result.plan.gapMatrix?.length" class="mb-3 overflow-x-auto">
          <div class="mb-1 text-[12px] font-medium text-gray-600">{{ t('能力差距') }}</div>
          <table class="w-full border-collapse text-[12px]">
            <thead>
              <tr class="bg-gray-50 text-left text-gray-500">
                <th class="border border-gray-200 px-2 py-1">{{ t('能力项') }}</th>
                <th class="border border-gray-200 px-2 py-1">{{ t('JD 要求') }}</th>
                <th class="border border-gray-200 px-2 py-1">{{ t('简历现状') }}</th>
                <th class="border border-gray-200 px-2 py-1">{{ t('缺口') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(gap, idx) in result.plan.gapMatrix" :key="idx" class="text-gray-700">
                <td class="border border-gray-200 px-2 py-1">{{ gap.skill }}</td>
                <td class="border border-gray-200 px-2 py-1">{{ gap.required }}</td>
                <td class="border border-gray-200 px-2 py-1">{{ gap.current }}</td>
                <td class="border border-gray-200 px-2 py-1">{{ gap.gap }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="result.plan.stages?.length">
          <div class="mb-1 text-[12px] font-medium text-gray-600">{{ t('阶段安排') }}</div>
          <div v-for="(stage, idx) in result.plan.stages" :key="idx" class="mb-2 rounded border border-gray-200 p-2.5">
            <div class="mb-1 text-[12px] font-medium text-brand">{{ stage.period }} · {{ stage.focus }}</div>
            <ul class="mb-1 space-y-0.5 text-[12px] leading-5 text-gray-700">
              <li v-for="(line, i) in stage.items" :key="i">· {{ line }}</li>
            </ul>
            <div v-if="stage.deliverable" class="text-[12px] text-gray-500">{{ t('可验收产出') }}：{{ stage.deliverable }}</div>
          </div>
        </div>

        <div v-if="result.plan.resources?.length">
          <div class="mb-1 text-[12px] font-medium text-gray-600">{{ t('推荐资源') }}</div>
          <ul class="space-y-0.5 text-[12px] leading-5 text-gray-700">
            <li v-for="(line, idx) in result.plan.resources" :key="idx">· {{ line }}</li>
          </ul>
        </div>
      </section>
    </div>
  </BaseDrawer>
</template>
