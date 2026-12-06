<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';
import { useResumeStore } from '@/composables/useResumeStore';
import { useTheme } from '@/composables/useTheme';
import { useI18n } from '@/composables/useI18n';
import ResumeRenderer from '@/components/ResumeRenderer.vue';
import Toolbar from '@/components/editor/Toolbar.vue';
import VersionHistoryPanel from '@/components/editor/VersionHistoryPanel.vue';
import AiHistoryPanel from '@/components/editor/AiHistoryPanel.vue';
import AiReviewDrawer from '@/components/editor/AiReviewDrawer.vue';
import AuthDrawer from '@/components/editor/AuthDrawer.vue';
import BillingDrawer from '@/components/editor/BillingDrawer.vue';
import AdminDashboardDrawer from '@/components/editor/AdminDashboardDrawer.vue';
import ToastHost from '@/components/ui/ToastHost.vue';
import Icon from '@/components/Icon.vue';
import { useToast } from '@/composables/useToast';
import { consumeAuthFragment, fetchSession, setAuthToken } from '@/api/auth';
import type { Session } from '@/api/auth';

const store = useResumeStore();
const freeMode = __FREE_MODE__;
const { config, theme, template, sampleId, samples, loading, loadError, isEdit, query, historyOpen, aiPanelOpen, aiDrawerOpen, versions, aiRecords } = store;
const { lang, t } = useI18n();
const toast = useToast();

/** 主题色 -> CSS 变量 */
useTheme(theme);

const pageTitle = computed(() =>
  query.user ? `${query.user}'s resume` : 'Resume Generator',
);

watch(
  pageTitle,
  value => {
    if (typeof document !== 'undefined') document.title = value;
  },
  { immediate: true },
);

onMounted(() => store.load());

const authOpen = ref(false);
const billingOpen = ref(false);
const dashboardOpen = ref(false);
const authSession = ref<Session | null>(null);
const loggedIn = computed(() => !!authSession.value?.loggedIn);
const pendingEditAfterLogin = ref(false);

const versionCount = computed(() => versions.value.length);
const aiRecordCount = computed(() => aiRecords.value.length);

/** 未登录点编辑：弹出右侧登录入口，登录后自动进入编辑模式 */
function requestEdit() {
  if (loggedIn.value) {
    store.setMode('edit');
    return;
  }
  pendingEditAfterLogin.value = true;
  authOpen.value = true;
  toast.info(t('请先登录后再编辑简历'));
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && (historyOpen.value || aiPanelOpen.value)) {
    store.setSidePanel('none');
  }
}
onMounted(() => window.addEventListener('keydown', onKeydown));
onUnmounted(() => window.removeEventListener('keydown', onKeydown));

onMounted(async () => {
  // GitHub OAuth 回调会把 token 放在 URL fragment，先消费再查会话
  const fragment = consumeAuthFragment();
  if (fragment.token) setAuthToken(fragment.token);
  if (fragment.error) toast.error(fragment.error);
  authSession.value = await fetchSession();
  if (fragment.token && authSession.value?.loggedIn) {
    toast.success(t('GitHub 登录成功'));
    window.dispatchEvent(new Event('resume-auth-changed'));
  }
});

async function onLoggedIn(s: Session) {
  authSession.value = s;
  // 登录/退出后通知 AI 抽屉按新身份重新拉额度
  window.dispatchEvent(new Event('resume-auth-changed'));
  if (s.loggedIn && pendingEditAfterLogin.value) {
    pendingEditAfterLogin.value = false;
    authOpen.value = false;
    await nextTick();
    store.setMode('edit');
    toast.success(t('已进入编辑模式'));
  }
}

const githubLink = computed(
  () => `https://github.com/${query.user}/${query.user}/blob/${query.branch}/resume.json`,
);
</script>

<template>
  <div class="min-h-screen bg-gray-100">
    <ToastHost />

    <!-- 全局抽屉：AI 分析 / 邮箱登录 -->
    <AiReviewDrawer :visible="aiDrawerOpen" @close="store.closeAiDrawer()" />
    <AuthDrawer
      :visible="authOpen"
      @close="authOpen = false"
      @logged-in="onLoggedIn"
    />
    <BillingDrawer
      v-if="!freeMode"
      :visible="billingOpen"
      :logged-in="loggedIn"
      @close="billingOpen = false"
      @need-login="authOpen = true"
    />
    <AdminDashboardDrawer
      v-if="!freeMode"
      :visible="dashboardOpen"
      @close="dashboardOpen = false"
    />

    <!-- 顶部栏 -->
    <header
      class="no-print flex flex-wrap items-center justify-between gap-2 border-b border-gray-200 bg-white px-4 py-3"
    >
      <div class="flex items-center gap-2">
        <Icon name="profile" size="20" class="text-brand" />
        <span class="text-[15px] font-medium text-gray-800">
          {{ pageTitle }}
        </span>
      </div>

      <div class="flex items-center gap-2">
        <button
          v-if="!freeMode"
          class="flex items-center gap-1 rounded border border-brand px-3 py-1 text-[13px] text-brand hover:bg-brand/5"
          :title="t('订阅与档位')"
          @click="billingOpen = true"
        >
          <Icon name="crown" size="14" />{{ t('订阅') }}
        </button>
        <button
          v-if="!freeMode"
          class="flex items-center gap-1 rounded border border-gray-300 px-3 py-1 text-[13px] text-gray-700 hover:bg-gray-50"
          :title="t('运营看板')"
          @click="dashboardOpen = true"
        >
          <Icon name="schedule" size="14" />{{ t('看板') }}
        </button>
        <button
          class="flex items-center gap-1 rounded border border-gray-300 px-3 py-1 text-[13px] text-gray-700 hover:bg-gray-50"
          :title="loggedIn ? t('已登录账号') : freeMode ? t('登录以跨设备同步') : t('登录以绑定 AI 分析额度')"
          @click="authOpen = true"
        >
          <Icon :name="loggedIn ? 'check' : 'mail'" size="14" />
          <span class="max-w-[160px] truncate">{{ loggedIn ? authSession?.email : t('登录') }}</span>
        </button>

        <select
          :value="sampleId"
          class="max-w-[180px] rounded border border-brand/40 bg-brand/5 px-2 py-1 text-[13px] text-brand outline-none focus:border-brand"
          :title="t('切换示例简历模板')"
          @change="store.applySample(($event.target as HTMLSelectElement).value)"
        >
          <option v-for="s in samples" :key="s.id" :value="s.id">
            {{ s.name }} · {{ s.industry }}
          </option>
        </select>

        <select
          :value="lang"
          class="rounded border border-gray-300 px-2 py-1 text-[13px] outline-none focus:border-brand"
          @change="store.setLanguage(($event.target as HTMLSelectElement).value)"
        >
          <option value="zh_CN">简体中文</option>
          <option value="en_US">English</option>
        </select>

        <button
          class="flex items-center gap-1 rounded border border-gray-300 px-3 py-1 text-[13px] text-gray-700 hover:bg-gray-50"
          @click="isEdit ? store.setMode('view') : requestEdit()"
        >
          <Icon :name="isEdit ? 'eye' : 'edit'" size="14" />
          {{ isEdit ? t('预览') : t('编辑') }}
        </button>
      </div>
    </header>

    <!-- 编辑模式工具栏 -->
    <Toolbar v-if="isEdit" />

    <main class="relative flex items-start p-3">
      <!-- 左侧浮层触发器：贴屏幕边缘，不占简历宽度；fixed 相对视口，避免长简历把按钮推到视口外 -->
      <div class="no-print pointer-events-none fixed inset-y-0 left-0 z-30 flex w-[46px] items-center">
        <div class="pointer-events-auto flex w-full flex-col gap-2">
          <button
            class="flex h-[78px] w-[42px] flex-col items-center justify-center gap-1.5 rounded-r-xl border border-l-0 px-1 text-[12px] shadow-sm backdrop-blur transition-all"
            :class="
              historyOpen
                ? 'border-brand bg-brand/10 text-brand'
                : 'border-gray-200 bg-white/95 text-gray-500 hover:bg-brand/5 hover:text-brand'
            "
            :title="historyOpen ? t('收起历史版本') : t('展开历史版本')"
            @click="store.toggleHistory()"
          >
            <Icon name="clock" size="18" />
            <span class="[writing-mode:vertical-rl] tracking-[0.15em]">
              {{ t('历史') }}{{ versionCount ? ` ${versionCount}` : '' }}
            </span>
          </button>

          <button
            class="flex h-[78px] w-[42px] flex-col items-center justify-center gap-1.5 rounded-r-xl border border-l-0 px-1 text-[12px] shadow-sm backdrop-blur transition-all"
            :class="
              aiPanelOpen
                ? 'border-brand bg-brand/10 text-brand'
                : 'border-gray-200 bg-white/95 text-gray-500 hover:bg-brand/5 hover:text-brand'
            "
            :title="aiPanelOpen ? t('收起 AI 分析记录') : t('展开 AI 分析记录')"
            @click="store.toggleAiPanel()"
          >
            <Icon name="sparkles" size="18" />
            <span class="[writing-mode:vertical-rl] tracking-[0.15em]">
              {{ t('分析') }}{{ aiRecordCount ? ` ${aiRecordCount}` : '' }}
            </span>
          </button>
        </div>
      </div>

      <!-- 浮层面板：点遮罩或按 ESC 收起 -->
      <Transition name="panel-fade">
        <div
          v-if="historyOpen || aiPanelOpen"
          class="no-print fixed inset-0 z-20 bg-black/10"
          @click="store.setSidePanel('none')"
        />
      </Transition>
      <Transition name="panel-slide">
        <div
          v-if="historyOpen || aiPanelOpen"
          class="no-print fixed bottom-3 left-[52px] top-[112px] z-30 w-[320px] max-w-[calc(100vw-64px)]"
        >
          <VersionHistoryPanel
            v-if="historyOpen"
            class="h-full max-h-none w-full overflow-auto rounded-xl border border-gray-200 shadow-xl"
          />
          <AiHistoryPanel
            v-if="aiPanelOpen"
            class="h-full max-h-none w-full overflow-auto rounded-xl border border-gray-200 shadow-xl"
          />
        </div>
      </Transition>

      <div class="flex w-full justify-center">
      <!-- 加载中 -->
      <div v-if="loading" class="py-20 text-[13px] text-gray-500">
        {{ t('加载中') }}...
      </div>

      <!-- 加载失败 -->
      <div
        v-else-if="loadError"
        class="mt-10 max-w-[520px] rounded border border-gray-200 bg-white p-6 text-[13px] text-gray-700 shadow"
      >
        <div class="mb-2 font-medium text-gray-900">
          {{ t('获取简历信息失败') }}
        </div>
        <div class="mb-4 leading-6">
          {{ t('请检查用户名或简历信息是否位于') }}
          <a
            :href="githubLink"
            target="_blank"
            class="text-brand underline"
          >{{ githubLink }}</a>
        </div>
        <button
          class="rounded bg-brand px-3 py-2 text-white hover:opacity-90"
          @click="requestEdit"
        >
          {{ t('进入在线编辑') }}
        </button>
      </div>

      <!-- 简历 -->
      <ResumeRenderer
        v-else
        :value="config"
        :theme="theme"
        :template="template"
      />
      </div>
    </main>
  </div>
</template>

<style scoped>
.panel-fade-enter-active,
.panel-fade-leave-active {
  transition: opacity 0.18s ease;
}
.panel-fade-enter-from,
.panel-fade-leave-to {
  opacity: 0;
}
.panel-slide-enter-active,
.panel-slide-leave-active {
  transition: transform 0.22s ease, opacity 0.18s ease;
}
.panel-slide-enter-from,
.panel-slide-leave-to {
  transform: translateX(-16px);
  opacity: 0;
}
</style>
