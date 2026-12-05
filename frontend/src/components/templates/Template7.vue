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
  <!-- 1:1 对称双栏，打印时强制两栏 -->
  <div class="resume-sheet resume-content print-split-even grid w-full grid-cols-1 bg-white shadow-sheet sheet:grid-cols-2 sheet:w-a4 sheet:min-h-a4">
    <!-- 左栏 -->
    <div class="px-[20px] pb-[24px] pt-[24px] sheet:pl-[24px]">
      <div class="mb-[14px] border-b-2 pb-[10px]" :style="{ borderColor: color }">
        <div class="flex items-center gap-3">
          <img
            v-if="!avatar?.hidden && avatar?.src"
            :src="avatar.src"
            :class="avatar.shape === 'square' ? 'rounded' : 'rounded-full'"
            class="block object-cover"
            :style="{ width: (avatar?.size ?? '64') + 'px', height: (avatar?.size ?? '64') + 'px' }"
            alt="avatar"
          />
          <div>
            <div class="text-[22px] font-bold leading-[28px]" :style="{ color }">{{ profile?.name }}</div>
            <div v-if="profile?.positionTitle" class="text-[12px] text-gray-600">{{ profile.positionTitle }}</div>
          </div>
        </div>
        <div class="mt-2 flex flex-col gap-[2px] text-[11px] text-gray-700">
          <span v-if="profile?.mobile">{{ profile.mobile }}</span>
          <span v-if="profile?.email">{{ profile.email }}</span>
          <span v-if="profile?.github" class="cursor-pointer underline" @click="openLink(profile.github)">GitHub</span>
          <span v-if="profile?.zhihu" class="cursor-pointer underline" @click="openLink(profile.zhihu)">知乎</span>
          <span v-if="profile?.workPlace">{{ t('工作地') }}: {{ profile.workPlace }}</span>
          <span v-if="profile?.workExpYear">{{ t('工作经验') }}: {{ profile.workExpYear }}</span>
        </div>
      </div>

      <ModuleSection v-if="aboutme.length" class="mb-[12px]">
        <template #title><div class="mb-[4px] text-[14px] font-bold" :style="{ color }">{{ titleMap.aboutme }}</div></template>
        <p v-for="(line, idx) in aboutme" :key="idx" class="text-[12px] leading-[18px] text-gray-700">{{ line }}</p>
      </ModuleSection>

      <ModuleSection v-if="educationList.length" class="mb-[12px]">
        <template #title><div class="mb-[4px] text-[14px] font-bold" :style="{ color }">{{ titleMap.educationList }}</div></template>
        <div v-for="(e, idx) in educationList" :key="idx" class="module-item mb-[8px]">
          <b class="text-[12px]">{{ e.school }}</b>
          <div class="text-[12px] text-gray-700">{{ e.major }} · {{ e.academic_degree }}</div>
          <div class="text-[11px] text-gray-500">{{ timeRange(e.edu_time) }}</div>
        </div>
      </ModuleSection>

      <ModuleSection v-if="skillList.length" class="mb-[12px]">
        <template #title><div class="mb-[4px] text-[14px] font-bold" :style="{ color }">{{ titleMap.skillList }}</div></template>
        <div v-for="(s, idx) in skillList" :key="idx" class="module-item mb-[6px]">
          <div class="flex justify-between text-[12px]"><b>{{ s.skill_name }}</b><span class="text-gray-500">{{ s.skill_level }}</span></div>
          <div v-if="s.skill_desc" class="text-[11px] text-gray-600">{{ s.skill_desc }}</div>
        </div>
      </ModuleSection>

      <ModuleSection v-if="awardList.length">
        <template #title><div class="mb-[4px] text-[14px] font-bold" :style="{ color }">{{ titleMap.awardList }}</div></template>
        <div v-for="(a, idx) in awardList" :key="idx" class="module-item mb-[4px] text-[12px] leading-[18px]">
          {{ a.award_info }} <span v-if="a.award_time" class="text-gray-500">{{ a.award_time }}</span>
        </div>
      </ModuleSection>
    </div>

    <!-- 右栏 -->
    <div class="border-l border-gray-200 px-[20px] pb-[24px] pt-[24px] sheet:pr-[24px]">
      <ModuleSection v-if="workExpList.length" class="mb-[14px]" flow>
        <template #title>
          <div class="mb-[6px] flex items-center gap-2 text-[14px] font-bold" :style="{ color }">
            <Icon name="briefcase" size="15" />{{ titleMap.workExpList }}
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

      <ModuleSection v-if="projectList.length" class="mb-[14px]" flow>
        <template #title>
          <div class="mb-[6px] flex items-center gap-2 text-[14px] font-bold" :style="{ color: tagColor }">
            <Icon name="sparkles" size="15" />{{ titleMap.projectList }}
          </div>
        </template>
        <div v-for="(p, idx) in projectList" :key="idx" class="module-item mb-[10px]">
          <div class="flex flex-wrap items-baseline justify-between gap-2">
            <b class="text-[13px]">{{ p.project_name }}<span v-if="p.project_role" class="font-normal text-gray-600"> · {{ p.project_role }}</span></b>
            <span class="text-[11px] text-gray-500">{{ p.project_time }}</span>
          </div>
          <div v-if="p.project_desc" class="text-[12px] leading-[18px] text-gray-700">{{ p.project_desc }}</div>
          <pre v-if="p.project_content" class="mt-[2px] whitespace-pre-wrap font-sans text-[12px] leading-[18px] text-gray-700">{{ p.project_content }}</pre>
        </div>
      </ModuleSection>

      <ModuleSection v-if="workList.length">
        <template #title><div class="mb-[4px] text-[14px] font-bold" :style="{ color }">{{ titleMap.workList }}</div></template>
        <div v-for="(w, idx) in workList" :key="idx" class="module-item mb-[4px] text-[12px] leading-[18px]">
          <span v-if="w.visit_link" class="cursor-pointer underline" :style="{ color }" @click="openLink(w.visit_link)">{{ w.work_name }}</span>
          <b v-else>{{ w.work_name }}</b>
          <div v-if="w.work_desc" class="text-gray-600">{{ w.work_desc }}</div>
        </div>
      </ModuleSection>
    </div>
  </div>
</template>
