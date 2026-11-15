<script setup lang="ts">
import { onMounted } from 'vue';
import { useResumeStore } from '@/composables/useResumeStore';
import { useI18n } from '@/composables/useI18n';
import { useToast } from '@/composables/useToast';
import type { AiAnalysisRecord } from '@/api/ai';
import Icon from '../Icon.vue';

const store = useResumeStore();
const { t } = useI18n();
const toast = useToast();
const {
  aiRecords,
  loadAiRecords,
  deleteAiRecord,
  toggleAiRecordPin,
  restoreAiRecord,
  restoreAiRecordApplied,
  saveAiRecordAsVersion,
  openAiDrawer,
  toggleAiPanel,
} = store;

onMounted(() => loadAiRecords());

function formatTs(ts: number): string {
  const d = new Date(ts);
  const p = (n: number) => `${n}`.padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

function doRestoreBefore(record: AiAnalysisRecord) {
  if (window.confirm(t('确认恢复分析前简历'))) restoreAiRecord(record.id);
}

function doRestoreAfter(record: AiAnalysisRecord) {
  if (!record.appliedConfigSnapshot) {
    toast.warn(t('该记录尚未保存应用后快照，请先点「存应用后版本」生成快照'));
    return;
  }
  if (window.confirm(t('确认恢复应用后简历'))) restoreAiRecordApplied(record.id);
}

/** 按钮随记录状态命名，避免「存为历史版本」被误读成存当前版本 */
function versionButtonLabel(record: AiAnalysisRecord): string {
  return record.appliedIds.length ? t('存应用后版本') : t('存分析时版本');
}

function versionHint(record: AiAnalysisRecord): string {
  if (record.appliedIds.length && !record.appliedConfigSnapshot) {
    return t('旧记录未保存应用后快照，将另存当前编辑区的简历');
  }
  return record.appliedIds.length
    ? t('把这次分析应用改写后的简历另存到「历史版本」，可在那里一键恢复')
    : t('把这次分析时（应用改写前）的简历另存到「历史版本」');
}

function doDelete(record: AiAnalysisRecord) {
  if (window.confirm(t('确认删除'))) deleteAiRecord(record.id);
}

/** 导出全部记录为 JSON，作为 localStorage 之外的备份 */
function exportRecords() {
  const blob = new Blob([JSON.stringify(aiRecords.value, null, 2)], {
    type: 'application/json;charset=utf-8',
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'ai-analysis-records.json';
  link.click();
  URL.revokeObjectURL(url);
}
</script>

<template>
  <aside
    class="no-print sticky top-[112px] flex max-h-[calc(100vh-130px)] w-[280px] shrink-0 flex-col overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm"
  >
    <div class="flex items-center justify-between border-b border-gray-200 px-3 py-2">
      <span class="text-[14px] font-medium text-gray-800">{{ t('AI 分析记录') }}</span>
      <button
        class="rounded p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600"
        :title="t('收起')"
        @click="toggleAiPanel"
      >
        <Icon name="close" size="16" />
      </button>
    </div>

    <!-- 自动存档说明 + 备份导出 -->
    <div class="border-b border-gray-200 p-3">
      <div class="mb-1.5 text-[12px] leading-5 text-gray-500">
        {{ t('每次分析完成后自动保存到本地，可按时间戳重新打开逐条应用改写。') }}
      </div>
      <button
        class="w-full rounded border border-gray-300 py-1.5 text-[12px] text-gray-700 hover:bg-gray-50"
        @click="exportRecords"
      >
        {{ t('导出全部记录备份') }} ({{ aiRecords.length }})
      </button>
    </div>

    <div class="flex-1 overflow-y-auto p-3">
      <div
        v-if="!aiRecords.length"
        class="py-10 text-center text-[13px] text-gray-400"
      >
        {{ t('暂无 AI 分析记录') }}
      </div>

      <ul v-else class="space-y-2">
        <li
          v-for="record in aiRecords"
          :key="record.id"
          class="rounded border border-gray-200 p-2.5"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <div class="flex items-center gap-1.5">
                <Icon v-if="record.pinned" name="star" size="13" class="text-brand" />
                <span class="truncate text-[13px] font-medium text-gray-800">
                  {{ record.name }}
                </span>
              </div>
              <div class="mt-0.5 text-[12px] text-gray-400">{{ formatTs(record.createdAt) }}</div>
              <div v-if="record.input.goal" class="mt-1 truncate text-[12px] text-gray-500">
                {{ t('目标岗位') }}：{{ record.input.goal }}
              </div>
            </div>
          </div>

          <p v-if="record.result.summary" class="mt-1.5 line-clamp-2 text-[12px] leading-5 text-gray-600">
            {{ record.result.summary }}
          </p>

          <div class="mt-1.5 flex flex-wrap gap-1.5 text-[11px]">
            <span class="rounded bg-gray-100 px-1.5 py-0.5 text-gray-600">
              {{ record.result.rewrites.length }} {{ t('条改写') }}
            </span>
            <span
              v-if="record.appliedIds.length"
              class="rounded bg-green-50 px-1.5 py-0.5 text-green-700"
            >
              {{ t('已应用') }} {{ record.appliedIds.length }}
            </span>
            <span
              v-if="record.result.plan?.stages?.length"
              class="rounded bg-blue-50 px-1.5 py-0.5 text-blue-700"
            >
              {{ t('学习计划') }}
            </span>
          </div>

          <div class="mt-2 border-t border-gray-100 pt-2">
            <button
              class="mb-1.5 w-full rounded bg-brand py-1.5 text-[12px] text-white hover:opacity-90"
              @click="openAiDrawer(record)"
            >
              <Icon name="eye" size="12" class="mr-0.5" />{{ t('查看并应用改写') }}
            </button>
            <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
              <button
                class="text-[12px] text-brand hover:underline"
                :title="t('恢复该记录分析时（应用改写前）的简历')"
                @click="doRestoreBefore(record)"
              >
                {{ t('恢复分析前') }}
              </button>
              <button
                v-if="record.appliedIds.length"
                class="text-[12px] text-brand hover:underline"
                :title="t('恢复该记录应用改写后的简历')"
                @click="doRestoreAfter(record)"
              >
                {{ t('恢复应用后') }}
              </button>
              <button
                class="text-[12px] text-gray-500 hover:underline"
                :title="versionHint(record)"
                @click="saveAiRecordAsVersion(record.id)"
              >
                {{ versionButtonLabel(record) }}
              </button>
              <button class="text-[12px] text-gray-500 hover:underline" @click="toggleAiRecordPin(record.id)">
                {{ record.pinned ? t('取消置顶') : t('置顶') }}
              </button>
              <button class="ml-auto text-[12px] text-red-500 hover:underline" @click="doDelete(record)">
                <Icon name="trash" size="12" class="mr-0.5" />{{ t('删除') }}
              </button>
            </div>
          </div>
        </li>
      </ul>
    </div>
  </aside>
</template>
