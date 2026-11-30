<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from '@/composables/useI18n';
import { fetchAdminDashboard } from '@/api/billing';
import type { AdminDashboard } from '@/api/billing';
import BaseDrawer from '../ui/BaseDrawer.vue';
import Icon from '../Icon.vue';

defineProps<{ visible: boolean }>();
const emit = defineEmits<{ close: [] }>();

const { t } = useI18n();
const token = ref('');
const days = ref(30);
const data = ref<AdminDashboard | null>(null);
const loading = ref(false);
const error = ref('');

const apiCost = computed(() => {
  const usage = data.value?.usage as { costUsd?: number } | undefined;
  return usage?.costUsd ?? 0;
});

async function load() {
  if (!token.value.trim()) {
    error.value = t('请输入管理令牌');
    return;
  }
  loading.value = true;
  error.value = '';
  try {
    data.value = await fetchAdminDashboard(token.value.trim(), days.value);
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
    data.value = null;
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <BaseDrawer :visible="visible" :width="620" @close="emit('close')">
    <template #title>
      <span class="flex items-center gap-1.5">
        <Icon name="crown" size="18" class="text-brand" />
        {{ t('运营看板') }}
      </span>
    </template>

    <div class="mb-4 flex gap-2">
      <input
        v-model="token"
        type="password"
        :placeholder="t('管理令牌 ADMIN_TOKEN')"
        class="min-w-0 flex-1 rounded border border-gray-300 px-2 py-1.5 text-[13px] outline-none focus:border-brand"
        @keyup.enter="load"
      />
      <select v-model.number="days" class="rounded border border-gray-300 px-2 py-1.5 text-[13px]">
        <option :value="7">7 {{ t('天') }}</option>
        <option :value="30">30 {{ t('天') }}</option>
        <option :value="90">90 {{ t('天') }}</option>
      </select>
      <button class="shrink-0 rounded bg-brand px-3 py-1.5 text-[12px] text-white disabled:opacity-50" :disabled="loading" @click="load">
        {{ loading ? t('加载中…') : t('查询') }}
      </button>
    </div>

    <div v-if="error" class="mb-3 rounded border border-red-200 bg-red-50 p-2 text-[12px] text-red-600">{{ error }}</div>

    <template v-if="data">
      <div class="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <div class="rounded-lg border border-gray-200 p-3">
          <div class="text-[11px] text-gray-500">{{ t('付费订单') }}</div>
          <div class="mt-1 text-[18px] font-semibold text-gray-800">{{ data.orders.paid }}</div>
        </div>
        <div class="rounded-lg border border-gray-200 p-3">
          <div class="text-[11px] text-gray-500">{{ t('收入（元）') }}</div>
          <div class="mt-1 text-[18px] font-semibold text-green-600">¥{{ data.orders.revenueCny }}</div>
        </div>
        <div class="rounded-lg border border-gray-200 p-3">
          <div class="text-[11px] text-gray-500">{{ t('活跃用户') }}</div>
          <div class="mt-1 text-[18px] font-semibold text-gray-800">{{ data.activeUsers }}</div>
        </div>
        <div class="rounded-lg border border-gray-200 p-3">
          <div class="text-[11px] text-gray-500">{{ t('API 成本（美元）') }}</div>
          <div class="mt-1 text-[18px] font-semibold text-amber-600">${{ apiCost }}</div>
        </div>
      </div>

      <div class="mb-4 rounded-lg border border-gray-200 p-3">
        <h3 class="mb-2 text-[13px] font-medium text-gray-800">{{ t('订阅分布') }}</h3>
        <div v-if="!data.subscriptions.length" class="text-[12px] text-gray-400">{{ t('暂无有效订阅') }}</div>
        <div v-for="s in data.subscriptions" :key="s.plan_id" class="mb-1 flex justify-between text-[12px] text-gray-600">
          <span>{{ s.plan_id }}</span><span>{{ s.n }}</span>
        </div>
      </div>

      <div class="mb-4 rounded-lg border border-gray-200 p-3">
        <h3 class="mb-2 text-[13px] font-medium text-gray-800">{{ t('每日趋势') }}</h3>
        <div v-if="!data.trend.length" class="text-[12px] text-gray-400">{{ t('暂无调用数据') }}</div>
        <div v-for="row in data.trend" :key="row.day" class="mb-1 flex justify-between text-[12px] text-gray-600">
          <span>{{ row.day }}</span>
          <span>{{ row.calls }} {{ t('次') }} · ${{ row.cost_usd.toFixed(4) }}</span>
        </div>
      </div>

      <div class="rounded-lg border border-gray-200 p-3">
        <h3 class="mb-2 text-[13px] font-medium text-gray-800">{{ t('发票状态') }}</h3>
        <div class="flex flex-wrap gap-2 text-[12px] text-gray-600">
          <span v-for="(n, status) in data.invoices" :key="status" class="rounded bg-gray-100 px-2 py-1">{{ status }}: {{ n }}</span>
          <span v-if="!Object.keys(data.invoices).length" class="text-gray-400">{{ t('暂无发票申请') }}</span>
        </div>
      </div>
    </template>

    <div v-else-if="!loading" class="py-8 text-center text-[12px] text-gray-400">
      {{ t('输入管理令牌并查询以查看运营数据') }}
    </div>
  </BaseDrawer>
</template>
