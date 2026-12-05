<script setup lang="ts">
import type { ResumeConfig, ThemeConfig } from '@/types/resume';
import ModuleSection from '../ModuleSection.vue';
import { useTemplateBase } from './useTemplateBase';

const props = defineProps<{ value: ResumeConfig; theme: ThemeConfig }>();
const {
  titleMap, profile, aboutme, educationList, workExpList, projectList,
  skillList, awardList, workList, timeRange, openLink, t,
} = useTemplateBase(props);
</script>

<template>
  <!-- ATS 友好：无侧栏、无图标、无背景色、标准标题，打印时强制纯黑白 -->
  <div class="resume-sheet resume-content w-full bg-white shadow-sheet sheet:w-a4">
    <div class="px-[28px] py-[24px] text-[12px] leading-[17px] text-black">
      <div class="mb-[8px] text-center">
        <div class="text-[22px] font-bold tracking-wide">{{ profile?.name }}</div>
        <div v-if="profile?.positionTitle" class="mt-[2px] text-[13px]">{{ profile.positionTitle }}</div>
        <div class="mt-[4px] flex flex-wrap justify-center gap-x-3 gap-y-1 text-[11px]">
          <span v-if="profile?.mobile">{{ profile.mobile }}</span>
          <span v-if="profile?.email">{{ profile.email }}</span>
          <span v-if="profile?.github">{{ profile.github }}</span>
          <span v-if="profile?.zhihu">{{ profile.zhihu }}</span>
          <span v-if="profile?.workPlace">{{ profile.workPlace }}</span>
          <span v-if="profile?.workExpYear">{{ t('工作经验') }}: {{ profile.workExpYear }}</span>
        </div>
      </div>
      <hr class="my-[10px] border-black" />

      <ModuleSection v-if="aboutme.length" class="mb-[10px]">
        <template #title><h2 class="mb-[4px] text-[13px] font-bold uppercase">{{ titleMap.aboutme }}</h2></template>
        <p v-for="(line, idx) in aboutme" :key="idx">{{ line }}</p>
      </ModuleSection>

      <ModuleSection v-if="workExpList.length" class="mb-[10px]" flow>
        <template #title><h2 class="mb-[4px] text-[13px] font-bold uppercase">{{ titleMap.workExpList }}</h2></template>
        <div v-for="(w, idx) in workExpList" :key="idx" class="module-item mb-[8px]">
          <div class="flex justify-between gap-2">
            <b>{{ w.company_name }}<span v-if="w.department_name"> · {{ w.department_name }}</span></b>
            <span>{{ timeRange(w.work_time) }}</span>
          </div>
          <pre class="mt-[2px] whitespace-pre-wrap font-sans">{{ w.work_desc }}</pre>
        </div>
      </ModuleSection>

      <ModuleSection v-if="projectList.length" class="mb-[10px]" flow>
        <template #title><h2 class="mb-[4px] text-[13px] font-bold uppercase">{{ titleMap.projectList }}</h2></template>
        <div v-for="(p, idx) in projectList" :key="idx" class="module-item mb-[8px]">
          <div class="flex justify-between gap-2">
            <b>{{ p.project_name }}<span v-if="p.project_role"> · {{ p.project_role }}</span></b>
            <span>{{ p.project_time }}</span>
          </div>
          <div v-if="p.project_desc">{{ p.project_desc }}</div>
          <pre v-if="p.project_content" class="mt-[2px] whitespace-pre-wrap font-sans">{{ p.project_content }}</pre>
        </div>
      </ModuleSection>

      <ModuleSection v-if="educationList.length" class="mb-[10px]">
        <template #title><h2 class="mb-[4px] text-[13px] font-bold uppercase">{{ titleMap.educationList }}</h2></template>
        <div v-for="(e, idx) in educationList" :key="idx" class="module-item mb-[4px] flex justify-between gap-2">
          <span><b>{{ e.school }}</b> · {{ e.major }} · {{ e.academic_degree }}</span>
          <span>{{ timeRange(e.edu_time) }}</span>
        </div>
      </ModuleSection>

      <ModuleSection v-if="skillList.length" class="mb-[10px]">
        <template #title><h2 class="mb-[4px] text-[13px] font-bold uppercase">{{ titleMap.skillList }}</h2></template>
        <div class="flex flex-wrap gap-x-4 gap-y-1">
          <span v-for="(s, idx) in skillList" :key="idx">
            <b v-if="s.skill_name">{{ s.skill_name }}</b><span v-if="s.skill_desc">（{{ s.skill_desc }}）</span>
          </span>
        </div>
      </ModuleSection>

      <ModuleSection v-if="awardList.length" class="mb-[10px]">
        <template #title><h2 class="mb-[4px] text-[13px] font-bold uppercase">{{ titleMap.awardList }}</h2></template>
        <div v-for="(a, idx) in awardList" :key="idx" class="module-item mb-[2px] flex justify-between gap-2">
          <span>{{ a.award_info }}</span><span v-if="a.award_time">{{ a.award_time }}</span>
        </div>
      </ModuleSection>

      <ModuleSection v-if="workList.length">
        <template #title><h2 class="mb-[4px] text-[13px] font-bold uppercase">{{ titleMap.workList }}</h2></template>
        <div v-for="(w, idx) in workList" :key="idx" class="module-item mb-[4px]">
          <span v-if="w.visit_link" class="underline" @click="openLink(w.visit_link)">{{ w.work_name }}</span>
          <b v-else>{{ w.work_name }}</b>
          <span v-if="w.work_desc"> — {{ w.work_desc }}</span>
        </div>
      </ModuleSection>
    </div>
  </div>
</template>
