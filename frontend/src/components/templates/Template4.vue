<script setup lang="ts">
import type { ResumeConfig, ThemeConfig } from '@/types/resume';
import Icon from '../Icon.vue';
import ModuleSection from '../ModuleSection.vue';
import { useTemplateBase } from './useTemplateBase';

const props = defineProps<{ value: ResumeConfig; theme: ThemeConfig }>();
const {
  titleMap, profile, avatar, aboutme, educationList, workExpList, projectList,
  skillList, awardList, workList, color, tagColor, timeRange, openLink, t,
} = useTemplateBase(props);
</script>

<template>
  <div class="resume-sheet resume-content w-full bg-white shadow-sheet sheet:w-a4">
    <!-- 顶部大标题条 -->
    <div class="px-[26px] pb-[18px] pt-[22px] text-white" :style="{ backgroundColor: color }">
      <div class="flex items-center justify-between gap-4">
        <div>
          <div class="text-[26px] font-bold leading-[34px] tracking-wide">
            {{ profile?.name }}
          </div>
          <div v-if="profile?.positionTitle" class="mt-1 text-[14px] opacity-90">
            {{ profile.positionTitle }}
          </div>
        </div>
        <img
          v-if="!avatar?.hidden && avatar?.src"
          :src="avatar.src"
          :class="avatar.shape === 'square' ? 'rounded' : 'rounded-full'"
          class="block object-cover ring-2 ring-white/60"
          :style="{ width: (avatar?.size ?? '76') + 'px', height: (avatar?.size ?? '76') + 'px' }"
          alt="avatar"
        />
      </div>
      <div class="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[12px] opacity-95">
        <span v-if="profile?.mobile">{{ profile.mobile }}</span>
        <span v-if="profile?.email">{{ profile.email }}</span>
        <span v-if="profile?.workPlace">{{ t('工作地') }}: {{ profile.workPlace }}</span>
        <span v-if="profile?.workExpYear">{{ t('工作经验') }}: {{ profile.workExpYear }}</span>
        <span v-if="profile?.github" class="cursor-pointer" @click="openLink(profile.github)">GitHub</span>
        <span v-if="profile?.zhihu" class="cursor-pointer" @click="openLink(profile.zhihu)">知乎</span>
      </div>
    </div>

    <div class="px-[26px] py-[16px]">
      <!-- 项目优先：大卡片 -->
      <ModuleSection v-if="projectList.length" class="mb-[14px]">
        <template #title>
          <div class="mb-[8px] flex items-center gap-2">
            <Icon name="sparkles" size="16" :style="{ color }" />
            <span class="text-[16px] font-bold" :style="{ color }">{{ titleMap.projectList }}</span>
            <span class="h-px flex-1" :style="{ backgroundColor: color, opacity: 0.25 }" />
          </div>
        </template>
        <div
          v-for="(p, idx) in projectList"
          :key="idx"
          class="module-item mb-[12px] rounded-lg border-l-[3px] bg-gray-50 px-[14px] py-[10px]"
          :style="{ borderColor: color }"
        >
          <div class="flex flex-wrap items-baseline justify-between gap-2">
            <b class="text-[14px]">{{ p.project_name }}</b>
            <span v-if="p.project_time" class="text-[11px] text-gray-500">{{ p.project_time }}</span>
          </div>
          <div v-if="p.project_role" class="mt-[2px] text-[12px]" :style="{ color }">
            {{ p.project_role }}
          </div>
          <div v-if="p.project_desc" class="mt-[4px] text-[12px] leading-[18px] text-gray-700">
            {{ p.project_desc }}
          </div>
          <pre
            v-if="p.project_content"
            class="mt-[4px] whitespace-pre-wrap font-sans text-[12px] leading-[18px] text-gray-700"
          >{{ p.project_content }}</pre>
        </div>
      </ModuleSection>

      <!-- 技能标签云 -->
      <ModuleSection v-if="skillList.length" class="mb-[14px]">
        <template #title>
          <div class="mb-[8px] flex items-center gap-2">
            <Icon name="star" size="16" :style="{ color }" />
            <span class="text-[16px] font-bold" :style="{ color }">{{ titleMap.skillList }}</span>
            <span class="h-px flex-1" :style="{ backgroundColor: color, opacity: 0.25 }" />
          </div>
        </template>
        <div class="flex flex-wrap gap-2">
          <span
            v-for="(s, idx) in skillList"
            :key="idx"
            class="module-item rounded-full border px-[10px] py-[3px] text-[12px]"
            :style="{ borderColor: color, color, backgroundColor: `${tagColor}18` }"
          >
            {{ s.skill_name }}<span v-if="s.skill_level"> · {{ s.skill_level }}</span>
          </span>
        </div>
      </ModuleSection>

      <!-- 工作经历（紧凑） -->
      <ModuleSection v-if="workExpList.length" class="mb-[14px]" flow>
        <template #title>
          <div class="mb-[8px] flex items-center gap-2">
            <Icon name="briefcase" size="16" :style="{ color }" />
            <span class="text-[16px] font-bold" :style="{ color }">{{ titleMap.workExpList }}</span>
            <span class="h-px flex-1" :style="{ backgroundColor: color, opacity: 0.25 }" />
          </div>
        </template>
        <div v-for="(w, idx) in workExpList" :key="idx" class="module-item mb-[10px]">
          <div class="flex flex-wrap items-baseline justify-between gap-2">
            <b class="text-[13px]">{{ w.company_name }}<span v-if="w.department_name" class="font-normal text-gray-600"> · {{ w.department_name }}</span></b>
            <span class="text-[11px] text-gray-500">{{ timeRange(w.work_time) }}</span>
          </div>
          <pre class="mt-[2px] whitespace-pre-wrap font-sans text-[12px] leading-[18px] text-gray-700">{{ w.work_desc }}</pre>
        </div>
      </ModuleSection>

      <!-- 自我介绍 / 教育 / 作品 / 奖项放进浅色信息带 -->
      <div class="grid grid-cols-1 gap-3 sheet:grid-cols-2">
        <div>
          <ModuleSection v-if="aboutme.length" class="mb-[10px]">
            <template #title><div class="text-[14px] font-bold" :style="{ color }">{{ titleMap.aboutme }}</div></template>
            <p v-for="(line, idx) in aboutme" :key="idx" class="text-[12px] leading-[18px] text-gray-700">{{ line }}</p>
          </ModuleSection>
          <ModuleSection v-if="educationList.length" class="mb-[10px]">
            <template #title><div class="text-[14px] font-bold" :style="{ color }">{{ titleMap.educationList }}</div></template>
            <div v-for="(e, idx) in educationList" :key="idx" class="module-item mb-[6px] text-[12px] leading-[18px]">
              <b>{{ e.school }}</b> · {{ e.major }} · {{ e.academic_degree }}
              <span class="text-gray-500">{{ timeRange(e.edu_time) }}</span>
            </div>
          </ModuleSection>
        </div>
        <div>
          <ModuleSection v-if="awardList.length" class="mb-[10px]">
            <template #title><div class="text-[14px] font-bold" :style="{ color }">{{ titleMap.awardList }}</div></template>
            <div v-for="(a, idx) in awardList" :key="idx" class="module-item mb-[4px] text-[12px] leading-[18px]">
              {{ a.award_info }} <span v-if="a.award_time" class="text-gray-500">{{ a.award_time }}</span>
            </div>
          </ModuleSection>
          <ModuleSection v-if="workList.length">
            <template #title><div class="text-[14px] font-bold" :style="{ color }">{{ titleMap.workList }}</div></template>
            <div v-for="(w, idx) in workList" :key="idx" class="module-item mb-[4px] text-[12px] leading-[18px]">
              <span v-if="w.visit_link" class="cursor-pointer underline" :style="{ color }" @click="openLink(w.visit_link)">{{ w.work_name }}</span>
              <b v-else>{{ w.work_name }}</b>
              <div v-if="w.work_desc" class="text-gray-600">{{ w.work_desc }}</div>
            </div>
          </ModuleSection>
        </div>
      </div>
    </div>
  </div>
</template>
