<script setup lang="ts">
import { ref } from 'vue';
import { useResumeStore } from '@/composables/useResumeStore';
import { useI18n } from '@/composables/useI18n';
import { useToast } from '@/composables/useToast';
import {
  copyToClipboard,
  exportDataToLocal,
  printResume,
  readJsonFile,
} from '@/utils/exporter';
import ConfigDrawer from './ConfigDrawer.vue';
import Icon from '../Icon.vue';

const store = useResumeStore();
const { query } = store;
const { t } = useI18n();
const toast = useToast();

const fileInput = ref<HTMLInputElement | null>(null);

async function copyConfig() {
  const ok = await copyToClipboard(store.exportJson());
  toast[ok ? 'success' : 'error'](t('复制成功'));
}

function saveResume() {
  exportDataToLocal(
    store.exportJson(),
    `${query.user || 'resume'}'s resume info`,
  );
}

async function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  try {
    const data = await readJsonFile<Record<string, unknown>>(file);
    store.importJson(JSON.stringify(data));
    toast.success(t('上传配置已应用'));
  } catch {
    toast.error(t('上传文件有误'));
  } finally {
    input.value = '';
  }
}

function clearContent() {
  const message = t(
    '确定清空全部简历内容吗？此操作会覆盖本地缓存，历史版本不会被删除，可随时恢复。',
  );
  if (window.confirm(message)) store.clearContent();
}
</script>

<template>
  <div class="no-print sticky top-0 z-30 border-b border-gray-200 bg-white/95 backdrop-blur">
    <div class="mx-auto flex max-w-[1200px] flex-wrap items-center gap-2 px-4 py-2">
      <ConfigDrawer />

      <button
        class="flex items-center gap-1 rounded border border-gray-300 px-3 py-2 text-[13px] text-gray-700 hover:bg-gray-50"
        @click="copyConfig"
      >
        <Icon name="copy" size="14" />{{ t('复制配置') }}
      </button>

      <button
        class="flex items-center gap-1 rounded border border-gray-300 px-3 py-2 text-[13px] text-gray-700 hover:bg-gray-50"
        @click="saveResume"
      >
        <Icon name="save" size="14" />{{ t('保存简历') }}
      </button>

      <button
        class="flex items-center gap-1 rounded border border-gray-300 px-3 py-2 text-[13px] text-gray-700 hover:bg-gray-50"
        @click="fileInput?.click()"
      >
        <Icon name="upload" size="14" />{{ t('导入配置') }}
      </button>

      <input
        ref="fileInput"
        type="file"
        accept=".json"
        class="hidden"
        @change="onFileChange"
      />

      <button
        class="flex items-center gap-1 rounded border border-brand px-3 py-2 text-[13px] text-brand hover:bg-brand/5"
        @click="store.openAiDrawer()"
      >
        <Icon name="sparkles" size="14" />{{ t('AI 分析') }}
      </button>

      <button
        class="flex items-center gap-1 rounded border border-red-300 px-3 py-2 text-[13px] text-red-600 hover:bg-red-50"
        :title="t('清空全部简历内容，方便从零重写')"
        @click="clearContent"
      >
        <Icon name="trash" size="14" />{{ t('清空内容') }}
      </button>

      <button
        class="flex items-center gap-1 rounded bg-brand px-3 py-2 text-[13px] text-white hover:opacity-90"
        @click="printResume"
      >
        <Icon name="print" size="14" />{{ t('PDF 下载') }}
      </button>

    </div>
  </div>
</template>
