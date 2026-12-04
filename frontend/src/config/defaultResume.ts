import type { ThemeConfig } from '@/types/resume';
import { findSample } from './sampleResumes';

/** 默认主题 */
export const DEFAULT_THEME: ThemeConfig = {
  color: '#2f5785',
  tagColor: '#8bc34a',
};

/** 兼容导出：默认示例简历 = 示例模板中的 AI 应用工程师 */
export const DEFAULT_RESUME = findSample('ai').data;
