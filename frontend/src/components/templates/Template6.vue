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
    <div class="px-[26px] pb-[16px] pt-[22px]">
      <div class="flex items-center gap-4">
        <img
          v-if="!avatar?.hidden && avatar?.src"
          :src="avatar.src"
          :class="avatar.shape === 'square' ? 'rounded' : 'rounded-full'"
          class="block object-cover"
          :style="{ width: (avatar?.size ?? '72') + 'px', height: (avatar?.size ?? '72') + 'px' }"
          alt="avatar"
        />
        <div>
          <div class="text-[24px] font-bold leading-[32px]" :style="{ color }">{{ profile?.name }}</div>
          <div v-if="profile?.positionTitle" class="text-[13px] text-gray-600">{{ profile.positionTitle }}</div>
          <div class="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-gray-600">
            <span v-if="profile?.mobile">{{ profile.mobile }}</span>
            <span v-if="profile?.email">{{ profile.email }}</span>
            <span v-if="profile?.github" class="cursor-pointer underline" @click="openLink(profile.github)">GitHub</span>
            <span v-if="profile?.zhihu" class="cursor-pointer underline" @click="openLink(profile.zhihu)">知乎</span>
            <span v-if="profile?.workPlace">{{ profile.workPlace }}</span>
            <span v-if="profile?.workExpYear">{{ t('工作经验') }}: {{ profile.workExpYear }}</span>
          </div>
        </div>
      </div>

      <ModuleSection v-if="aboutme.length" class="mt-[12px]">
        <template #title><div class="text-[15px] font-bold" :style="{ color }">{{ titleMap.aboutme }}</div></template>
        <p v-for="(line, idx) in aboutme" :key="idx" class="text-[12px] leading-[18px] text-gray-700">{{ line }}</p>
      </ModuleSection>

      <!-- 时间轴：左边竖线 + 节点，右边内容 -->
      <ModuleSection v-if="workExpList.length || projectList.length || educationList.length" class="mt-[12px]" flow>
        <template #title>
          <div class="flex items-center gap-2 text-[15px] font-bold" :style="{ color }">
            <Icon name="clock" size="16" />{{ t('成长轨迹') }}
            <span class="h-px flex-1" :style="{ backgroundColor: color, opacity: 0.25 }" />
          </div>
        </template>

        <div class="relative pl-[18px]">
          <div class="absolute bottom-0 left-[5px] top-[6px] w-px" :style="{ backgroundColor: color, opacity: 0.4 }" />

          <div v-for="(w, idx) in workExpList" :key="'w'+idx" class="module-item relative mb-[12px]">
            <span class="absolute -left-[17px] top-[5px] h-[9px] w-[9px] rounded-full border-2 border-white" :style="{ backgroundColor: color }" />
            <div class="flex flex-wrap items-baseline justify-between gap-2">
              <b class="text-[13px]">{{ w.company_name }}<span v-if="w.department_name" class="font-normal text-gray-600"> · {{ w.department_name }}</span></b>
              <span class="text-[11px] text-gray-500">{{ timeRange(w.work_time) }}</span>
            </div>
            <div class="text-[11px] font-medium" :style="{ color }">{{ titleMap.workExpList }}</div>
            <pre class="mt-[2px] whitespace-pre-wrap font-sans text-[12px] leading-[18px] text-gray-700">{{ w.work_desc }}</pre>
          </div>

          <div v-for="(p, idx) in projectList" :key="'p'+idx" class="module-item relative mb-[12px]">
            <span class="absolute -left-[17px] top-[5px] h-[9px] w-[9px] rounded-full border-2 border-white" :style="{ backgroundColor: tagColor }" />
            <div class="flex flex-wrap items-baseline justify-between gap-2">
              <b class="text-[13px]">{{ p.project_name }}<span v-if="p.project_role" class="font-normal text-gray-600"> · {{ p.project_role }}</span></b>
              <span class="text-[11px] text-gray-500">{{ p.project_time }}</span>
            </div>
            <div class="text-[11px] font-medium" :style="{ color: tagColor }">{{ titleMap.projectList }}</div>
            <div v-if="p.project_desc" class="text-[12px] leading-[18px] text-gray-700">{{ p.project_desc }}</div>
            <pre v-if="p.project_content" class="mt-[2px] whitespace-pre-wrap font-sans text-[12px] leading-[18px] text-gray-700">{{ p.project_content }}</pre>
          </div>

          <div v-for="(e, idx) in educationList" :key="'e'+idx" class="module-item relative mb-[10px]">
            <span class="absolute -left-[17px] top-[5px] h-[9px] w-[9px] rounded-full border-2 border-white bg-gray-400" />
            <div class="flex flex-wrap items-baseline justify-between gap-2">
              <b class="text-[13px]">{{ e.school }} · {{ e.major }} · {{ e.academic_degree }}</b>
              <span class="text-[11px] text-gray-500">{{ timeRange(e.edu_time) }}</span>
            </div>
          </div>
        </div>
      </ModuleSection>

      <div class="grid grid-cols-2 gap-4">
        <ModuleSection v-if="skillList.length">
          <template #title><div class="text-[15px] font-bold" :style="{ color }">{{ titleMap.skillList }}</div></template>
          <div v-for="(s, idx) in skillList" :key="idx" class="mb-[4px]">
            <div class="flex justify-between text-[12px]"><span>{{ s.skill_name }}</span><span class="text-gray-500">{{ s.skill_level }}</span></div>
            <div class="mt-[2px] h-[4px] rounded bg-gray-100">
              <div class="h-[4px] rounded" :style="{ width: (s.skill_level ?? 0) + '%', backgroundColor: color }" />
            </div>
          </div>
        </ModuleSection>

        <div>
          <ModuleSection v-if="awardList.length" class="mb-[10px]">
            <template #title><div class="text-[15px] font-bold" :style="{ color }">{{ titleMap.awardList }}</div></template>
            <div v-for="(a, idx) in awardList" :key="idx" class="module-item mb-[4px] text-[12px] leading-[18px]">
              {{ a.award_info }} <span v-if="a.award_time" class="text-gray-500">{{ a.award_time }}</span>
            </div>
          </ModuleSection>
          <ModuleSection v-if="workList.length">
            <template #title><div class="text-[15px] font-bold" :style="{ color }">{{ titleMap.workList }}</div></template>
            <div v-for="(w, idx) in workList" :key="idx" class="module-item mb-[4px] text-[12px] leading-[18px]">
              <span v-if="w.visit_link" class="cursor-pointer underline" :style="{ color }" @click="openLink(w.visit_link)">{{ w.work_name }}</span>
              <b v-else>{{ w.work_name }}</b>
            </div>
          </ModuleSection>
        </div>
      </div>
    </div>
  </div>
</template>
