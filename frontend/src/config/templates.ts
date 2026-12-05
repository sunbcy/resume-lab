export interface TemplateDef {
  id: string;
  description: string;
  /** 用于模板选择卡的示意图（内联 SVG path，避免外部依赖） */
  preview: 'split' | 'simple' | 'card' | 'project' | 'ats' | 'timeline' | 'even';
}

export const TEMPLATES: TemplateDef[] = [
  {
    id: 'template1',
    description: '默认模板(适用于单页)',
    preview: 'split',
  },
  {
    id: 'template2',
    description: '简易模板',
    preview: 'simple',
  },
  {
    id: 'template3',
    description: '简易模板(适用于多页)',
    preview: 'card',
  },
  {
    id: 'template4',
    description: '项目驱动(作品导向)',
    preview: 'project',
  },
  {
    id: 'template5',
    description: 'ATS 极简(机器筛选友好)',
    preview: 'ats',
  },
  {
    id: 'template6',
    description: '时间轴(成长轨迹)',
    preview: 'timeline',
  },
  {
    id: 'template7',
    description: '对称双栏(均衡布局)',
    preview: 'even',
  },
];

export const DEFAULT_TEMPLATE = 'template1';
