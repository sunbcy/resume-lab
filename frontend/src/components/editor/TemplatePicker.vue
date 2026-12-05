<script setup lang="ts">
import { TEMPLATES } from '@/config/templates';
import { useResumeStore } from '@/composables/useResumeStore';
import { useI18n } from '@/composables/useI18n';

const { theme } = useResumeStore();
const { t } = useI18n();

const props = defineProps<{ template: string }>();
const emit = defineEmits<{ change: [value: string] }>();
</script>

<template>
  <div>
    <div class="mb-3 text-[13px] font-medium text-gray-800">
      {{ t('选择模板') }}
    </div>
    <div class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
      <div
        v-for="item in TEMPLATES"
        :key="item.id"
        class="cursor-pointer rounded border p-2 transition hover:shadow-md"
        :class="
          item.id === props.template
            ? 'border-brand ring-1 ring-brand'
            : 'border-gray-200'
        "
        @click="emit('change', item.id)"
      >
        <svg viewBox="0 0 60 82" class="h-[82px] w-full">
          <rect x="0" y="0" width="60" height="82" fill="#fff" stroke="#e5e7eb" />

          <!-- 默认模板：双栏 -->
          <template v-if="item.preview === 'split'">
            <rect x="3" y="5" width="23" height="72" fill="#f3f4f6" />
            <rect x="28" y="5" width="29" height="72" fill="#eef2f7" />
            <circle cx="14" cy="14" r="5" :fill="theme.color" opacity="0.3" />
            <rect x="7" y="24" width="15" height="3" rx="1" :fill="theme.color" />
            <rect x="7" y="31" width="12" height="2" rx="1" fill="#cbd5e1" />
            <rect x="7" y="36" width="14" height="2" rx="1" fill="#cbd5e1" />
            <rect x="32" y="10" width="20" height="4" rx="1" :fill="theme.color" />
            <rect x="32" y="20" width="20" height="2" rx="1" fill="#cbd5e1" />
            <rect x="32" y="25" width="16" height="2" rx="1" fill="#cbd5e1" />
            <rect x="32" y="35" width="20" height="4" rx="1" :fill="theme.color" />
            <rect x="32" y="45" width="18" height="2" rx="1" fill="#cbd5e1" />
          </template>

          <!-- 简易模板：单栏 -->
          <template v-else-if="item.preview === 'simple'">
            <circle cx="48" cy="12" r="6" :fill="theme.color" opacity="0.3" />
            <rect x="6" y="9" width="16" height="4" rx="1" :fill="theme.color" />
            <rect x="6" y="24" width="48" height="3" rx="1" :fill="theme.color" />
            <rect x="6" y="31" width="40" height="2" rx="1" fill="#cbd5e1" />
            <rect x="6" y="42" width="48" height="3" rx="1" :fill="theme.color" />
            <rect x="6" y="49" width="34" height="2" rx="1" fill="#cbd5e1" />
            <rect x="6" y="60" width="48" height="3" rx="1" :fill="theme.color" />
            <rect x="6" y="67" width="42" height="2" rx="1" fill="#cbd5e1" />
          </template>

          <!-- 多页模板：卡片 -->
          <template v-else-if="item.preview === 'card'">
            <rect x="5" y="7" width="50" height="16" rx="2" fill="#fff" stroke="#e5e7eb" />
            <rect x="5" y="7" width="50" height="4" rx="2" :fill="theme.color" />
            <rect x="5" y="28" width="50" height="16" rx="2" fill="#fff" stroke="#e5e7eb" />
            <rect x="5" y="28" width="50" height="4" rx="2" :fill="theme.color" />
            <rect x="5" y="49" width="50" height="16" rx="2" fill="#fff" stroke="#e5e7eb" />
            <rect x="5" y="49" width="50" height="4" rx="2" :fill="theme.color" />
          </template>

          <!-- 项目驱动：顶部色带 + 大项目卡 -->
          <template v-else-if="item.preview === 'project'">
            <rect x="0" y="0" width="60" height="14" :fill="theme.color" />
            <rect x="6" y="4" width="20" height="3" rx="1" fill="#fff" opacity="0.9" />
            <rect x="6" y="19" width="34" height="3" rx="1" :fill="theme.color" />
            <rect x="5" y="26" width="50" height="19" rx="2" fill="#f3f4f6" />
            <rect x="8" y="30" width="30" height="2.5" rx="1" :fill="theme.color" />
            <rect x="8" y="36" width="42" height="2" rx="1" fill="#cbd5e1" />
            <rect x="8" y="40" width="36" height="2" rx="1" fill="#cbd5e1" />
            <circle cx="10" cy="54" r="3" :fill="theme.color" opacity="0.6" />
            <circle cx="20" cy="54" r="3" :fill="theme.color" opacity="0.6" />
            <circle cx="30" cy="54" r="3" :fill="theme.color" opacity="0.6" />
            <circle cx="40" cy="54" r="3" :fill="theme.color" opacity="0.6" />
            <rect x="6" y="64" width="48" height="2" rx="1" fill="#cbd5e1" />
            <rect x="6" y="69" width="42" height="2" rx="1" fill="#cbd5e1" />
          </template>

          <!-- ATS 极简：纯横线 + 居中姓名 -->
          <template v-else-if="item.preview === 'ats'">
            <rect x="18" y="8" width="24" height="3" rx="1" fill="#374151" />
            <rect x="22" y="14" width="16" height="2" rx="1" fill="#9ca3af" />
            <line x1="5" y1="21" x2="55" y2="21" stroke="#374151" stroke-width="1" />
            <rect x="6" y="25" width="20" height="2" rx="1" fill="#374151" />
            <rect x="6" y="30" width="48" height="1.5" fill="#9ca3af" />
            <rect x="6" y="34" width="42" height="1.5" fill="#9ca3af" />
            <rect x="6" y="41" width="20" height="2" rx="1" fill="#374151" />
            <rect x="6" y="46" width="48" height="1.5" fill="#9ca3af" />
            <rect x="6" y="50" width="45" height="1.5" fill="#9ca3af" />
            <rect x="6" y="57" width="20" height="2" rx="1" fill="#374151" />
            <rect x="6" y="62" width="48" height="1.5" fill="#9ca3af" />
            <rect x="6" y="66" width="38" height="1.5" fill="#9ca3af" />
          </template>

          <!-- 时间轴：竖线 + 节点 -->
          <template v-else-if="item.preview === 'timeline'">
            <rect x="18" y="7" width="24" height="3" rx="1" :fill="theme.color" />
            <line x1="12" y1="18" x2="12" y2="72" :stroke="theme.color" stroke-width="1" opacity="0.5" />
            <circle cx="12" cy="24" r="2.5" :fill="theme.color" />
            <rect x="18" y="22" width="26" height="2" rx="1" fill="#374151" />
            <rect x="18" y="27" width="34" height="1.5" fill="#9ca3af" />
            <circle cx="12" cy="40" r="2.5" :fill="theme.color" />
            <rect x="18" y="38" width="30" height="2" rx="1" fill="#374151" />
            <rect x="18" y="43" width="36" height="1.5" fill="#9ca3af" />
            <circle cx="12" cy="56" r="2.5" :fill="theme.color" />
            <rect x="18" y="54" width="28" height="2" rx="1" fill="#374151" />
            <rect x="18" y="59" width="34" height="1.5" fill="#9ca3af" />
            <circle cx="12" cy="70" r="2.5" :fill="theme.color" />
            <rect x="18" y="68" width="24" height="2" rx="1" fill="#374151" />
          </template>

          <!-- 对称双栏：1:1 -->
          <template v-else>
            <rect x="3" y="5" width="26" height="72" fill="#f9fafb" />
            <rect x="31" y="5" width="26" height="72" fill="#fff" stroke="#e5e7eb" />
            <rect x="6" y="8" width="16" height="3" rx="1" :fill="theme.color" />
            <rect x="6" y="16" width="20" height="1.5" fill="#cbd5e1" />
            <rect x="6" y="21" width="18" height="1.5" fill="#cbd5e1" />
            <rect x="6" y="30" width="12" height="2" rx="1" :fill="theme.color" />
            <rect x="6" y="35" width="20" height="1.5" fill="#cbd5e1" />
            <rect x="6" y="40" width="16" height="1.5" fill="#cbd5e1" />
            <rect x="34" y="8" width="12" height="2" rx="1" :fill="theme.color" />
            <rect x="34" y="15" width="22" height="1.5" fill="#cbd5e1" />
            <rect x="34" y="20" width="20" height="1.5" fill="#cbd5e1" />
            <rect x="34" y="29" width="12" height="2" rx="1" :fill="theme.color" />
            <rect x="34" y="36" width="22" height="1.5" fill="#cbd5e1" />
            <rect x="34" y="41" width="18" height="1.5" fill="#cbd5e1" />
          </template>
        </svg>
        <div class="mt-2 text-center text-[11px] leading-4 text-gray-600">
          {{ t(item.description) }}
        </div>
      </div>
    </div>
  </div>
</template>
