import { computed, type ComputedRef } from 'vue';
import type { ResumeConfig, ThemeConfig } from '@/types/resume';
import { getDefaultTitleNameMap } from '@/config/titles';
import { useI18n } from '@/composables/useI18n';

/** 4 套新模板共用的字段抽取 / 标题映射 / 时间格式化逻辑 */
export function useTemplateBase(
  props: { value: ResumeConfig; theme: ThemeConfig },
): {
  titleMap: ComputedRef<NonNullable<ResumeConfig['titleNameMap']>>;
  profile: ComputedRef<ResumeConfig['profile']>;
  avatar: ComputedRef<ResumeConfig['avatar']>;
  aboutme: ComputedRef<string[]>;
  educationList: ComputedRef<NonNullable<ResumeConfig['educationList']>>;
  workExpList: ComputedRef<NonNullable<ResumeConfig['workExpList']>>;
  projectList: ComputedRef<NonNullable<ResumeConfig['projectList']>>;
  skillList: ComputedRef<NonNullable<ResumeConfig['skillList']>>;
  awardList: ComputedRef<NonNullable<ResumeConfig['awardList']>>;
  workList: ComputedRef<NonNullable<ResumeConfig['workList']>>;
  color: ComputedRef<string>;
  tagColor: ComputedRef<string>;
  timeRange: (time?: string | [string | undefined, string | number]) => string;
  openLink: (url?: string) => void;
  t: (key: string) => string;
} {
  const { t } = useI18n();

  const titleMap = computed(() => ({
    ...getDefaultTitleNameMap(t),
    ...(props.value.titleNameMap ?? {}),
  }));
  const profile = computed(() => props.value.profile);
  const avatar = computed(() => props.value.avatar);
  const aboutme = computed(() => (props.value.aboutme?.aboutme_desc ?? '').split('\n'));
  const educationList = computed(() => props.value.educationList ?? []);
  const workExpList = computed(() => props.value.workExpList ?? []);
  const projectList = computed(() => props.value.projectList ?? []);
  const skillList = computed(() => props.value.skillList ?? []);
  const awardList = computed(() => props.value.awardList ?? []);
  const workList = computed(() => props.value.workList ?? []);
  const color = computed(() => props.theme.color);
  const tagColor = computed(() => props.theme.tagColor || props.theme.color);

  const timeRange = (time?: string | [string | undefined, string | number]) => {
    if (typeof time === 'string') return time;
    const [start, end] = time ?? [];
    if (!start && !end) return '';
    return `${start ?? ''}${end ? ` ~ ${end}` : ` ${t('至今')}`}`;
  };

  const openLink = (url?: string) => url && window.open(url, '_blank');

  return {
    titleMap, profile, avatar, aboutme, educationList, workExpList, projectList,
    skillList, awardList, workList, color, tagColor, timeRange, openLink, t,
  };
}
