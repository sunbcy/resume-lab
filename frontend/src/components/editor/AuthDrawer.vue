<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useI18n } from '@/composables/useI18n';
import { useToast } from '@/composables/useToast';
import { useResumeStore } from '@/composables/useResumeStore';
import {
  fetchAuthConfig,
  fetchSession,
  logout,
  sendCode,
  setAuthToken,
  verifyCode,
} from '@/api/auth';
import type { AuthConfig, Session, SendCodeResult } from '@/api/auth';
import { fetchGithubAuthUrl } from '@/api/auth';
import { redeemCode } from '@/api/redeem';
import { downloadSnapshot, uploadSnapshot } from '@/api/sync';
import BaseDrawer from '../ui/BaseDrawer.vue';
import Icon from '../Icon.vue';

defineProps<{ visible: boolean }>();
const emit = defineEmits<{ close: []; loggedIn: [Session] }>();

const { t } = useI18n();
const toast = useToast();
const store = useResumeStore();
const freeMode = __FREE_MODE__;

const authConfig = ref<AuthConfig | null>(null);
const session = ref<Session | null>(null);
const checking = ref(true);
const email = ref('');
const code = ref('');
const sending = ref(false);
const verifying = ref(false);
const error = ref('');
const cooldown = ref(0);
const devCode = ref('');
/** 验证码位数：优先后端 /api/auth/config 返回值，默认 6 */
const codeLength = computed(() => authConfig.value?.codeLength ?? 6);
const redeemInput = ref('');
const redeeming = ref(false);
const githubLoading = ref(false);
const syncing = ref(false);
const syncingDown = ref(false);

onMounted(async () => {
  const [cfg, sess] = await Promise.all([fetchAuthConfig(), fetchSession()]);
  authConfig.value = cfg;
  session.value = sess;
  checking.value = false;
  if (sess?.loggedIn) emit('loggedIn', sess);
});

function startCooldown(seconds: number) {
  cooldown.value = seconds;
  const timer = window.setInterval(() => {
    cooldown.value -= 1;
    if (cooldown.value <= 0) {
      cooldown.value = 0;
      window.clearInterval(timer);
    }
  }, 1000);
}

async function doSendCode() {
  error.value = '';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value.trim())) {
    error.value = t('请输入正确的邮箱地址');
    return;
  }
  sending.value = true;
  try {
    const res: SendCodeResult = await sendCode(email.value.trim());
    if (!res.sent) {
      cooldown.value = res.cooldown;
      toast.warn(t('请稍后再发送验证码'));
      return;
    }
    toast.success(
      res.mode === 'smtp'
        ? t('验证码已发送，请查收邮件')
        : t('开发模式：验证码已写入后端日志'),
    );
    if (res.devCode) {
      devCode.value = res.devCode;
      toast.info(t('开发模式验证码：{code}').replace('{code}', res.devCode));
    }
    startCooldown(res.cooldown);
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    sending.value = false;
  }
}

async function doVerify() {
  error.value = '';
  const trimmed = code.value.trim();
  if (!new RegExp(`^\\d{${codeLength.value}}$`).test(trimmed)) {
    error.value = t('请输入 {n} 位数字验证码').replace('{n}', String(codeLength.value));
    return;
  }
  verifying.value = true;
  try {
    const res = await verifyCode(email.value.trim(), code.value.trim());
    setAuthToken(res.token);
    const sess = await fetchSession();
    session.value = sess;
    toast.success(t('登录成功'));
    if (sess) emit('loggedIn', sess);
    code.value = '';
    devCode.value = '';
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    verifying.value = false;
  }
}

async function doSyncUpload() {
  error.value = '';
  syncing.value = true;
  try {
    await Promise.all([
      uploadSnapshot('config', store.config.value),
      uploadSnapshot('versions', store.versions.value),
      uploadSnapshot('aiRecords', store.aiRecords.value),
    ]);
    toast.success(t('已同步到云端'));
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    syncing.value = false;
  }
}

async function doSyncDownload() {
  error.value = '';
  if (!window.confirm(t('从云端拉取会覆盖当前简历、历史版本与 AI 记录，确定继续？'))) return;
  syncingDown.value = true;
  try {
    const bundle = await downloadSnapshot();
    store.applyRemoteSync({
      config: bundle.config?.payload as typeof store.config.value | undefined,
      versions: bundle.versions?.payload as typeof store.versions.value | undefined,
      aiRecords: bundle.aiRecords?.payload as typeof store.aiRecords.value | undefined,
    });
    toast.success(t('已从云端恢复'));
    window.dispatchEvent(new Event('resume-auth-changed'));
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    syncingDown.value = false;
  }
}

async function doGithubLogin() {
  error.value = '';
  githubLoading.value = true;
  try {
    const url = await fetchGithubAuthUrl();
    window.location.href = url;
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
    githubLoading.value = false;
  }
}

async function doRedeem() {
  error.value = '';
  if (!redeemInput.value.trim()) {
    error.value = t('请输入兑换码');
    return;
  }
  redeeming.value = true;
  try {
    const res = await redeemCode(redeemInput.value);
    if (res.alreadyRedeemed) {
      toast.info(t('该兑换码已兑换过，额度不会重复发放'));
    } else {
      toast.success(
        t('兑换成功：已开通 24 小时通行证（{n} 次）').replace('{n}', `${res.grantedUses ?? 50}`),
      );
      redeemInput.value = '';
    }
    window.dispatchEvent(new Event('resume-auth-changed'));
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err);
  } finally {
    redeeming.value = false;
  }
}

async function doLogout() {
  await logout();
  session.value = null;
  toast.success(t('已退出登录'));
  emit('loggedIn', { loggedIn: false, email: '', subject: '', expiresAt: 0, authEnabled: true });
}
</script>

<template>
  <BaseDrawer :visible="visible" :width="440" @close="emit('close')">
    <template #title>
      <span class="flex items-center gap-1.5">
        <Icon name="mail" size="18" class="text-brand" />
        {{ t('邮箱登录') }}
      </span>
    </template>

    <div v-if="checking" class="py-8 text-center text-[13px] text-gray-500">
      {{ t('加载中') }}...
    </div>

    <div v-else-if="!authConfig?.enabled" class="rounded border border-amber-200 bg-amber-50 p-3 text-[12px] text-amber-700">
      {{ t('邮箱登录未启用，请联系管理员在后端配置 AUTH_ENABLED。') }}
    </div>

    <!-- 已登录 -->
    <div v-else-if="session?.loggedIn" class="space-y-4">
      <div class="rounded-lg border border-green-200 bg-green-50 p-4">
        <div class="mb-1 flex items-center gap-1.5 text-[13px] font-medium text-green-700">
          <Icon name="check" size="16" />{{ t('已登录') }}
        </div>
        <div class="text-[13px] text-gray-700">{{ session.email }}</div>
        <div class="mt-1 text-[11px] text-gray-500">
          {{ t('身份标识') }}：<code class="rounded bg-white/70 px-1">{{ session.subject }}</code>
        </div>
      </div>
      <div class="text-[12px] leading-5 text-gray-500">
        {{ freeMode ? t('登录后可跨设备同步简历与历史版本') : t('登录后，AI 分析额度将按邮箱累计，不受浏览器设备限制。') }}
      </div>

      <!-- 兑换码开通 24h 通行证（免费版隐藏） -->
      <div v-if="!freeMode" class="rounded-lg border border-brand/30 bg-brand/5 p-3">
        <label class="mb-1.5 block text-[13px] font-medium text-gray-700">{{ t('兑换码开通通行证') }}</label>
        <div class="flex gap-2">
          <input
            v-model="redeemInput"
            placeholder="XXXX-XXXX-XXXX"
            class="min-w-0 flex-1 rounded border border-gray-300 bg-white px-2 py-1.5 text-[13px] uppercase tracking-wider outline-none focus:border-brand"
            @keyup.enter="doRedeem"
          />
          <button
            class="shrink-0 rounded bg-brand px-3 py-1.5 text-[12px] text-white hover:opacity-90 disabled:opacity-50"
            :disabled="redeeming"
            @click="doRedeem"
          >
            {{ redeeming ? t('兑换中…') : t('兑换') }}
          </button>
        </div>
        <div class="mt-1.5 text-[11px] leading-4 text-gray-500">
          {{ t('每个兑换码仅可兑换一次，开通后 24 小时内可额外使用通行证次数。') }}
        </div>
        <div v-if="error" class="mt-2 rounded border border-red-200 bg-red-50 p-2 text-[12px] text-red-600">
          {{ error }}
        </div>
      </div>

      <!-- 云端同步 -->
      <div class="rounded-lg border border-gray-200 p-3">
        <label class="mb-1.5 block text-[13px] font-medium text-gray-700">{{ t('云端同步') }}</label>
        <div class="flex gap-2">
          <button
            class="flex-1 rounded border border-gray-300 py-1.5 text-[12px] text-gray-700 hover:bg-gray-50 disabled:opacity-50"
            :disabled="syncing"
            @click="doSyncUpload"
          >
            {{ syncing ? t('上传中…') : t('上传到云端') }}
          </button>
          <button
            class="flex-1 rounded border border-gray-300 py-1.5 text-[12px] text-gray-700 hover:bg-gray-50 disabled:opacity-50"
            :disabled="syncingDown"
            @click="doSyncDownload"
          >
            {{ syncingDown ? t('拉取中…') : t('从云端恢复') }}
          </button>
        </div>
        <div class="mt-1.5 text-[11px] leading-4 text-gray-500">
          {{ t('把简历、历史版本与 AI 分析记录备份到你的账号；恢复会覆盖本地数据。') }}
        </div>
      </div>

      <button
        class="w-full rounded border border-red-300 py-2 text-[13px] text-red-600 hover:bg-red-50"
        @click="doLogout"
      >
        {{ t('退出登录') }}
      </button>
    </div>

    <!-- 未登录 -->
    <div v-else class="space-y-4">
      <button
        v-if="authConfig?.githubEnabled"
        class="flex w-full items-center justify-center gap-2 rounded border border-gray-800 bg-gray-900 py-2 text-[13px] text-white hover:opacity-90 disabled:opacity-50"
        :disabled="githubLoading"
        @click="doGithubLogin"
      >
        <Icon name="github" size="16" />
        {{ githubLoading ? t('跳转中…') : t('使用 GitHub 登录') }}
      </button>

      <div v-if="authConfig?.githubEnabled" class="flex items-center gap-2 text-[11px] text-gray-400">
        <span class="h-px flex-1 bg-gray-200" />{{ t('或使用邮箱') }}<span class="h-px flex-1 bg-gray-200" />
      </div>

      <div class="rounded border border-gray-200 bg-gray-50 p-3 text-[12px] leading-5 text-gray-600">
        {{ t('输入邮箱获取验证码，登录后 AI 分析额度与邮箱绑定，可跨设备使用。') }}
        <span v-if="authConfig.mode === 'dev'" class="mt-1 block text-amber-600">
          {{ t('当前为开发模式（未配置 SMTP）：验证码写入后端日志，不会真的发邮件。') }}
        </span>
      </div>

      <label class="block text-[13px] font-medium text-gray-700">{{ t('邮箱地址') }}</label>
      <input
        v-model="email"
        type="email"
        :placeholder="t('如：you@example.com')"
        class="w-full rounded border border-gray-300 px-2 py-1.5 text-[13px] outline-none focus:border-brand"
      />

      <div class="flex gap-2">
        <input
          v-model="code"
          :maxlength="codeLength"
          inputmode="numeric"
          :placeholder="t('{n} 位验证码').replace('{n}', String(codeLength))"
          class="min-w-0 flex-1 rounded border border-gray-300 px-2 py-1.5 text-[13px] tracking-widest outline-none focus:border-brand"
        />
        <button
          class="shrink-0 rounded border border-brand px-3 py-1.5 text-[12px] text-brand hover:bg-brand/5 disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="sending || cooldown > 0"
          @click="doSendCode"
        >
          {{ cooldown > 0 ? `${cooldown}s` : t('获取验证码') }}
        </button>
      </div>

      <div
        v-if="devCode"
        class="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-[12px] text-amber-700"
      >
        {{ t('开发模式验证码') }}：<b class="tracking-widest">{{ devCode }}</b>
      </div>

      <div v-if="error" class="rounded border border-red-200 bg-red-50 p-2 text-[12px] text-red-600">
        {{ error }}
      </div>

      <button
        class="w-full rounded bg-brand py-2 text-[13px] text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
        :disabled="verifying"
        @click="doVerify"
      >
        {{ verifying ? t('登录中…') : t('登录') }}
      </button>
    </div>
  </BaseDrawer>
</template>
