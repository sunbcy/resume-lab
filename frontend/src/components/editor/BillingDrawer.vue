<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { useI18n } from '@/composables/useI18n';
import { useToast } from '@/composables/useToast';
import {
  createOrder,
  fetchInvoices,
  fetchOrders,
  fetchPaymentConfig,
  fetchPlans,
  fetchSubscription,
  payOrder,
  requestInvoice,
} from '@/api/billing';
import type { Invoice, Order, PaymentConfig, Plan, Subscription } from '@/api/billing';
import BaseDrawer from '../ui/BaseDrawer.vue';
import Icon from '../Icon.vue';

defineProps<{ visible: boolean; loggedIn: boolean }>();
const emit = defineEmits<{ close: []; needLogin: [] }>();

const { t } = useI18n();
const toast = useToast();

const plans = ref<Plan[]>([]);
const subscription = ref<Subscription | null>(null);
const orders = ref<Order[]>([]);
const invoices = ref<Invoice[]>([]);
const paymentConfig = ref<PaymentConfig | null>(null);
const loading = ref(true);
const busyPlan = ref('');
const error = ref('');

const invoiceFor = ref('');
const invoiceTitle = ref('');
const invoiceTaxNo = ref('');
const invoiceEmail = ref('');

function formatTs(ts?: number): string {
  if (!ts) return '—';
  const d = new Date(ts);
  const p = (n: number) => `${n}`.padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

async function loadData() {
  loading.value = true;
  error.value = '';
  try {
    const [p, s, cfg] = await Promise.all([
      fetchPlans(), fetchSubscription(), fetchPaymentConfig(),
    ]);
    plans.value = p;
    subscription.value = s;
    paymentConfig.value = cfg;
    if (s?.active || s?.loginRequired === false) {
      const [o, i] = await Promise.all([fetchOrders(), fetchInvoices()]);
      orders.value = o;
      invoices.value = i;
    }
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    loading.value = false;
  }
}

onMounted(loadData);

async function doOrder(plan: Plan) {
  if (!plan || plan.priceCny <= 0) return;
  if (!subscription.value?.active && !subscription.value?.loginRequired) {
    emit('needLogin');
    return;
  }
  busyPlan.value = plan.id;
  error.value = '';
  try {
    const order = await createOrder(plan.id);
    if (paymentConfig.value?.provider === 'paddle' && order.checkoutUrl) {
      window.location.href = order.checkoutUrl;
      return;
    }
    toast.success(t('订单已创建') + ` · ${order.orderNo}`);
    await loadData();
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    busyPlan.value = '';
  }
}

function goCheckout(order: Order) {
  if (order.checkoutUrl) window.location.href = order.checkoutUrl;
  else error.value = t('该订单暂无支付链接，请重新下单');
}

async function doPay(order: Order) {
  busyPlan.value = order.orderNo;
  error.value = '';
  try {
    const res = await payOrder(order.orderNo);
    toast.success(res.alreadyPaid ? t('该订单已支付') : t('支付成功，权益已开通'));
    await loadData();
    window.dispatchEvent(new Event('resume-auth-changed'));
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    busyPlan.value = '';
  }
}

async function doInvoice() {
  error.value = '';
  if (!invoiceFor.value || !invoiceTitle.value.trim() || !invoiceEmail.value.trim()) {
    error.value = t('请选择订单并填写发票抬头与接收邮箱');
    return;
  }
  try {
    const res = await requestInvoice(
      invoiceFor.value, invoiceTitle.value, invoiceTaxNo.value, invoiceEmail.value.trim(),
    );
    toast.success(t('发票申请已提交：{no}').replace('{no}', res.invoiceNo));
    invoiceFor.value = '';
    invoiceTitle.value = '';
    invoiceTaxNo.value = '';
    invoiceEmail.value = '';
    await loadData();
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  }
}
</script>

<template>
  <BaseDrawer :visible="visible" :width="560" @close="emit('close')">
    <template #title>
      <span class="flex items-center gap-1.5">
        <Icon name="crown" size="18" class="text-brand" />
        {{ t('订阅与档位') }}
      </span>
    </template>

    <div v-if="loading" class="py-8 text-center text-[13px] text-gray-500">{{ t('加载中') }}...</div>

    <template v-else>
      <div v-if="error" class="mb-3 rounded border border-red-200 bg-red-50 p-2 text-[12px] text-red-600">
        {{ error }}
      </div>

      <!-- 当前订阅 -->
      <div class="mb-4 rounded-lg border p-3" :class="subscription?.active ? 'border-green-200 bg-green-50' : 'border-gray-200 bg-gray-50'">
        <div class="text-[13px] font-medium text-gray-800">
          {{ t('当前档位') }}：{{ subscription?.active ? (plans.find(p => p.id === subscription?.planId)?.name ?? subscription?.planId) : t('免费版') }}
        </div>
        <div v-if="subscription?.active" class="mt-1 text-[12px] text-gray-600">
          {{ t('到期时间') }}：{{ formatTs(subscription.expiresAt) }}
        </div>
        <div v-else-if="!loggedIn" class="mt-1 text-[12px] text-amber-600">
          {{ t('登录后查看订阅与订单') }}
        </div>
      </div>

      <!-- 档位卡片 -->
      <div class="mb-4 grid grid-cols-1 gap-2 sm:grid-cols-2">
        <div v-for="plan in plans" :key="plan.id" class="rounded-lg border border-gray-200 p-3">
          <div class="flex items-center justify-between">
            <div class="text-[13px] font-medium text-gray-800">{{ plan.name }}</div>
            <div class="text-[13px] font-semibold text-brand">
              {{ plan.priceCny === 0 ? t('免费') : `¥${plan.priceCny}` }}
              <span class="text-[11px] font-normal text-gray-400">{{ plan.period === 'month' ? t('/月') : t('/次') }}</span>
            </div>
          </div>
          <ul class="mt-2 space-y-0.5 text-[12px] leading-5 text-gray-600">
            <li v-for="f in plan.features" :key="f">· {{ f }}</li>
          </ul>
          <button
            v-if="plan.priceCny > 0"
            class="mt-2 w-full rounded bg-brand py-1.5 text-[12px] text-white hover:opacity-90 disabled:opacity-50"
            :disabled="busyPlan === plan.id"
            @click="doOrder(plan)"
          >
            {{ busyPlan === plan.id ? t('处理中…') : t('选择此档位') }}
          </button>
        </div>
      </div>

      <!-- 我的订单 -->
      <div v-if="orders.length" class="mb-4">
        <h3 class="mb-1.5 text-[13px] font-medium text-gray-800">{{ t('我的订单') }}</h3>
        <div v-for="o in orders" :key="o.orderNo" class="mb-1.5 flex items-center gap-2 rounded border border-gray-200 px-2 py-1.5 text-[12px]">
          <span class="min-w-0 flex-1 truncate text-gray-600">{{ o.orderNo }} · ¥{{ o.amountCny }}</span>
          <span class="rounded px-1.5 py-0.5" :class="o.status === 'paid' ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-600'">
            {{ o.status }}
          </span>
          <button
            v-if="o.status === 'pending'"
            class="shrink-0 rounded bg-brand px-2 py-1 text-[11px] text-white disabled:opacity-50"
            :disabled="busyPlan === o.orderNo"
            @click="paymentConfig?.provider === 'paddle' ? goCheckout(o) : doPay(o)"
          >
            {{ busyPlan === o.orderNo ? '…' : (paymentConfig?.provider === 'paddle' ? t('继续支付') : t('模拟支付')) }}
          </button>
          <button
            v-if="o.status === 'paid'"
            class="shrink-0 rounded border border-gray-300 px-2 py-1 text-[11px] text-gray-600"
            @click="invoiceFor = o.orderNo; invoiceTitle = ''"
          >
            {{ t('申请发票') }}
          </button>
        </div>
      </div>

      <!-- 发票申请 -->
      <div v-if="invoiceFor" class="mb-4 rounded-lg border border-brand/30 bg-brand/5 p-3">
        <h3 class="mb-2 text-[13px] font-medium text-gray-800">{{ t('申请发票') }} · {{ invoiceFor }}</h3>
        <input v-model="invoiceTitle" :placeholder="t('发票抬头')" class="mb-2 w-full rounded border border-gray-300 bg-white px-2 py-1.5 text-[13px] outline-none focus:border-brand" />
        <input v-model="invoiceTaxNo" :placeholder="t('税号（可选）')" class="mb-2 w-full rounded border border-gray-300 bg-white px-2 py-1.5 text-[13px] outline-none focus:border-brand" />
        <input v-model="invoiceEmail" type="email" :placeholder="t('接收邮箱')" class="mb-2 w-full rounded border border-gray-300 bg-white px-2 py-1.5 text-[13px] outline-none focus:border-brand" />
        <button class="rounded bg-brand px-3 py-1.5 text-[12px] text-white hover:opacity-90" @click="doInvoice">
          {{ t('提交申请') }}
        </button>
      </div>

      <div v-if="invoices.length">
        <h3 class="mb-1.5 text-[13px] font-medium text-gray-800">{{ t('我的发票') }}</h3>
        <div v-for="inv in invoices" :key="inv.invoiceNo" class="mb-1 flex items-center gap-2 text-[12px] text-gray-600">
          <span class="min-w-0 flex-1 truncate">{{ inv.title }} · ¥{{ inv.amountCny }}</span>
          <span class="text-gray-400">{{ inv.status }}</span>
        </div>
      </div>

      <div class="mt-4 text-[11px] leading-4 text-gray-400">
        {{ paymentConfig?.provider === 'paddle'
          ? t('通过 Paddle 安全支付，支持支付宝 / 微信；支付完成后会自动开通权益。')
          : t('当前为内测模式：支付由「模拟支付」按钮触发，未接入真实支付渠道。') }}
      </div>
    </template>
  </BaseDrawer>
</template>
