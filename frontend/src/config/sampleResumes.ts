import type { ResumeConfig } from '@/types/resume';

/**
 * 首页展示用的示例简历模板（全部为虚构人物/公司，仅用于产品演示）。
 * 每个模板都是完整 ResumeConfig，含 en_US locale 覆盖。
 */
export interface SampleResume {
  id: string;
  /** 切换器显示名 */
  name: string;
  /** 行业标签 */
  industry: string;
  /** 目标薪资区间（仅用于示例说明，不写入简历正文） */
  salary: string;
  /** 该示例演示的模板风格，切换示例时同步切换 */
  template: string;
  data: ResumeConfig;
}

const avatar = { src: undefined, hidden: false, shape: 'circle' as const };

/** 1. AI 应用工程师（默认展示） */
const aiEngineer: ResumeConfig = {
  avatar,
  profile: {
    name: '陈默',
    email: 'chenmo@example.com',
    mobile: '138****2046',
    github: 'https://github.com/chenmo-ai',
    workExpYear: '5 年',
    workPlace: '北京',
    positionTitle: '大模型应用工程师',
  },
  educationList: [
    {
      edu_time: ['2018.09', '2021.06'],
      school: '某某大学',
      major: '计算机技术',
      academic_degree: '硕士',
    },
    {
      edu_time: ['2014.09', '2018.06'],
      school: '某某大学',
      major: '软件工程',
      academic_degree: '本科',
    },
  ],
  awardList: [
    { award_info: '公司年度技术突破奖', award_time: '2025' },
    { award_info: '大模型应用创新大赛 一等奖', award_time: '2024' },
  ],
  workExpList: [
    {
      company_name: '星澜智能',
      department_name: 'AI 应用部',
      work_time: ['2023.07', '至今'],
      work_desc: `1. 负责企业知识库 RAG 系统从 0 到 1 建设，召回准确率由 62% 提升至 89%\n2. 主导多轮客服 Agent 落地，人工转接率下降 40%，日均处理对话 2 万+\n3. 搭建 LLM 应用评测体系，覆盖幻觉率、响应时延、成本等 12 项指标`,
    },
    {
      company_name: '云启科技',
      department_name: '算法部',
      work_time: ['2021.07', '2023.06'],
      work_desc: `1. 负责 NLP 文本分类与信息抽取模型研发，线上准确率 91%\n2. 参与智能搜索系统建设，负责 query 理解与召回排序优化`,
    },
  ],
  skillList: [
    { skill_name: 'Python', skill_desc: '5 年工程经验', skill_level: 92 },
    { skill_name: 'LangChain / LlamaIndex', skill_desc: '大模型应用编排', skill_level: 88 },
    { skill_name: 'RAG / 向量数据库', skill_desc: '混合检索与重排序', skill_level: 90 },
    { skill_name: 'LoRA / QLoRA 微调', skill_desc: '领域模型适配', skill_level: 82 },
    { skill_name: 'Docker / Kubernetes', skill_desc: '服务化部署', skill_level: 80 },
  ],
  projectList: [
    {
      project_name: '企业知识库 RAG 平台',
      project_role: '技术负责人',
      project_time: '2024.03 - 2025.02',
      project_desc: '面向内部 2000+ 员工的知识问答系统，覆盖产品文档、工单与会议纪要。',
      project_content: `1. 设计 BM25 + 向量混合检索与重排序方案，召回准确率 62% → 89%\n2. 引入 RAGAS 自动评测，幻觉率降至 3%，答案可溯源\n3. 完成服务化部署，峰值 QPS 120，P95 时延 1.4s`,
    },
    {
      project_name: '多轮客服 Agent',
      project_role: '核心开发',
      project_time: '2023.08 - 2024.02',
      project_desc: '基于 Function Calling 的多轮对话系统，对接订单、退款、工单等 8 个业务系统。',
      project_content: `1. 设计意图识别 + 槽位填充 + 工具调用链路，人工转接率下降 40%\n2. 引入对话记忆压缩，长对话成功率提升至 94%\n3. 日均处理对话 2 万+，平均响应 1.2s`,
    },
  ],
  workList: [],
  aboutme: {
    aboutme_desc: `🌱 5 年 AI 应用研发经验，专注大模型落地与 RAG 系统建设\n主导企业知识库、智能客服等核心项目，具备可量化业务结果\n熟悉从模型微调、检索优化到服务化部署的完整链路`,
  },
  locales: {
    en_US: {
      profile: {
        name: 'Chen Mo',
        email: 'chenmo@example.com',
        mobile: '138****2046',
        github: 'https://github.com/chenmo-ai',
        workExpYear: '5 years',
        workPlace: 'Beijing, China',
        positionTitle: 'LLM Application Engineer',
      },
      educationList: [
        { edu_time: ['2018.09', '2021.06'], school: 'A Top-5 University', major: 'Computer Technology', academic_degree: 'M.S.' },
        { edu_time: ['2014.09', '2018.06'], school: 'A Top-100 University', major: 'Software Engineering', academic_degree: 'B.E.' },
      ],
      awardList: [
        { award_info: 'Annual Technical Breakthrough Award', award_time: '2025' },
        { award_info: 'First Prize, LLM Application Innovation Contest', award_time: '2024' },
      ],
      workExpList: [
        {
          company_name: 'Xinglan AI',
          department_name: 'AI Application Dept.',
          work_time: ['2023.07', 'Present'],
          work_desc: `1. Built enterprise knowledge-base RAG system from scratch, improving recall accuracy from 62% to 89%\n2. Led multi-turn customer-service Agent, reducing human handoff rate by 40% with 20K+ daily conversations\n3. Built LLM evaluation framework covering 12 metrics including hallucination, latency and cost`,
        },
        {
          company_name: 'Yunqi Tech',
          department_name: 'Algorithm Dept.',
          work_time: ['2021.07', '2023.06'],
          work_desc: `1. Developed NLP classification and information-extraction models with 91% online accuracy\n2. Optimized query understanding and ranking for a smart search system`,
        },
      ],
      skillList: [
        { skill_name: 'Python', skill_desc: '5 years of engineering', skill_level: 92 },
        { skill_name: 'LangChain / LlamaIndex', skill_desc: 'LLM orchestration', skill_level: 88 },
        { skill_name: 'RAG / Vector DB', skill_desc: 'Hybrid retrieval & reranking', skill_level: 90 },
        { skill_name: 'LoRA / QLoRA', skill_desc: 'Domain adaptation', skill_level: 82 },
        { skill_name: 'Docker / Kubernetes', skill_desc: 'Service deployment', skill_level: 80 },
      ],
      projectList: [
        {
          project_name: 'Enterprise Knowledge-Base RAG Platform',
          project_role: 'Tech Lead',
          project_time: '2024.03 - 2025.02',
          project_desc: 'Knowledge Q&A for 2,000+ employees across docs, tickets and meeting notes.',
          project_content: `1. Designed BM25 + vector hybrid retrieval with reranking, recall 62% → 89%\n2. Introduced RAGAS evaluation, hallucination down to 3% with traceable sources\n3. Shipped as a service: 120 peak QPS, 1.4s P95 latency`,
        },
        {
          project_name: 'Multi-turn Customer Service Agent',
          project_role: 'Core Developer',
          project_time: '2023.08 - 2024.02',
          project_desc: 'Function-calling dialog system integrated with 8 business systems.',
          project_content: `1. Built intent + slot-filling + tool-call pipeline, handoff rate down 40%\n2. Added memory compression, long-dialog success rate up to 94%\n3. 20K+ daily conversations at 1.2s average response`,
        },
      ],
      aboutme: {
        aboutme_desc: `🌱 5 years in AI application development, focused on LLM products and RAG systems\nLed core projects with measurable business outcomes\nFull-stack knowledge from model tuning and retrieval to production deployment`,
      },
    },
  },
};

/** 2. 储能 BMS 算法工程师 */
const batteryEngineer: ResumeConfig = {
  avatar,
  profile: {
    name: '林舟',
    email: 'linzhou@example.com',
    mobile: '139****7318',
    github: 'https://github.com/linzhou-bms',
    workExpYear: '6 年',
    workPlace: '深圳',
    positionTitle: 'BMS 算法工程师',
  },
  educationList: [
    { edu_time: ['2017.09', '2020.06'], school: '某某大学', major: '电气工程', academic_degree: '硕士' },
    { edu_time: ['2013.09', '2017.06'], school: '某某大学', major: '自动化', academic_degree: '本科' },
  ],
  awardList: [
    { award_info: '储能技术攻关先进个人', award_time: '2025' },
    { award_info: '发明专利 3 项（BMS 方向）', award_time: '2024' },
  ],
  workExpList: [
    {
      company_name: '锐能储能',
      department_name: '电池系统部',
      work_time: ['2021.03', '至今'],
      work_desc: `1. 负责工商业储能 BMS 核心算法开发与量产落地，累计出货 800+MWh\n2. 主导 SOC/SOH 估准算法优化，SOC 误差由 5% 收敛至 2% 以内\n3. 建立功能安全流程，通过 ISO 26262 ASIL-B 体系审核`,
    },
    {
      company_name: '动力系统研究院',
      department_name: '电控室',
      work_time: ['2020.07', '2021.02'],
      work_desc: `1. 参与车用电池管理系统的算法仿真与台架验证\n2. 负责 CAN 通信协议栈与故障处理策略开发`,
    },
  ],
  skillList: [
    { skill_name: '嵌入式 C', skill_desc: '量产代码开发', skill_level: 90 },
    { skill_name: 'MATLAB / Simulink', skill_desc: '建模与仿真', skill_level: 88 },
    { skill_name: 'BMS 算法', skill_desc: 'SOC/SOH/均衡策略', skill_level: 92 },
    { skill_name: 'ISO 26262', skill_desc: '功能安全流程', skill_level: 78 },
    { skill_name: 'CAN 总线', skill_desc: '通信协议与诊断', skill_level: 85 },
  ],
  projectList: [
    {
      project_name: '工商业储能 BMS',
      project_role: '算法负责人',
      project_time: '2022.01 - 2024.06',
      project_desc: '面向 280Ah 电芯的储能电池管理系统，覆盖 50kW/100kWh 标准柜。',
      project_content: `1. 基于扩展卡尔曼滤波优化 SOC 估算，全温域误差 < 2%\n2. 设计主动均衡策略，容量利用率提升 6%\n3. 完成量产导入，累计出货 800+MWh，现场失效率 < 0.3%`,
    },
    {
      project_name: '光储一体化 EMS 调度',
      project_role: '核心开发',
      project_time: '2023.05 - 2025.03',
      project_desc: '面向园区光储系统的能量管理与峰谷套利策略。',
      project_content: `1. 建立负荷预测 + 电价优化模型，投资回收期缩短 1.2 年\n2. 实现多柜并联协调控制，支持 20 台设备协同\n3. 接入云端监控，实现远程诊断与 OTA 升级`,
    },
  ],
  workList: [],
  aboutme: {
    aboutme_desc: `🌱 6 年电池管理系统研发经验，专注 BMS 算法与储能系统\n主导产品累计出货 800+MWh，具备从算法到量产的完整经验\n持有 3 项 BMS 方向发明专利，熟悉功能安全体系`,
  },
  locales: {
    en_US: {
      profile: {
        name: 'Lin Zhou',
        email: 'linzhou@example.com',
        mobile: '139****7318',
        github: 'https://github.com/linzhou-bms',
        workExpYear: '6 years',
        workPlace: 'Shenzhen, China',
        positionTitle: 'BMS Algorithm Engineer',
      },
      educationList: [
        { edu_time: ['2017.09', '2020.06'], school: 'A Top-100 University', major: 'Electrical Engineering', academic_degree: 'M.S.' },
        { edu_time: ['2013.09', '2017.06'], school: 'A Key University', major: 'Automation', academic_degree: 'B.E.' },
      ],
      awardList: [
        { award_info: 'Energy Storage Technology Pioneer', award_time: '2025' },
        { award_info: '3 invention patents in BMS', award_time: '2024' },
      ],
      workExpList: [
        {
          company_name: 'Ruinen Energy Storage',
          department_name: 'Battery Systems Dept.',
          work_time: ['2021.03', 'Present'],
          work_desc: `1. Developed and mass-produced core BMS algorithms for C&I storage, 800+MWh shipped\n2. Optimized SOC/SOH estimation, cutting SOC error from 5% to under 2%\n3. Established functional-safety process and passed ISO 26262 ASIL-B audit`,
        },
        {
          company_name: 'Power Systems Research Institute',
          department_name: 'Electronic Control Lab',
          work_time: ['2020.07', '2021.02'],
          work_desc: `1. Simulated and validated EV battery-management algorithms\n2. Developed CAN protocol stack and fault-handling strategies`,
        },
      ],
      skillList: [
        { skill_name: 'Embedded C', skill_desc: 'Production code', skill_level: 90 },
        { skill_name: 'MATLAB / Simulink', skill_desc: 'Modeling & simulation', skill_level: 88 },
        { skill_name: 'BMS Algorithms', skill_desc: 'SOC/SOH/balancing', skill_level: 92 },
        { skill_name: 'ISO 26262', skill_desc: 'Functional safety', skill_level: 78 },
        { skill_name: 'CAN Bus', skill_desc: 'Protocols & diagnostics', skill_level: 85 },
      ],
      projectList: [
        {
          project_name: 'C&I Energy Storage BMS',
          project_role: 'Algorithm Lead',
          project_time: '2022.01 - 2024.06',
          project_desc: 'BMS for 280Ah cells in 50kW/100kWh standard cabinets.',
          project_content: `1. EKF-based SOC estimation with <2% error across full temperature range\n2. Active balancing strategy improving capacity utilization by 6%\n3. Mass production: 800+MWh shipped, field failure rate <0.3%`,
        },
        {
          project_name: 'Solar-Storage EMS Dispatch',
          project_role: 'Core Developer',
          project_time: '2023.05 - 2025.03',
          project_desc: 'Energy management and peak-shaving strategy for campus solar-storage systems.',
          project_content: `1. Load forecasting + tariff optimization shortened payback by 1.2 years\n2. Coordinated control for 20 parallel cabinets\n3. Cloud monitoring with remote diagnostics and OTA`,
        },
      ],
      aboutme: {
        aboutme_desc: `🌱 6 years in BMS R&D, specializing in algorithms and energy storage\nLed products with 800+MWh shipped, full cycle from algorithm to mass production\n3 BMS patents, familiar with functional-safety systems`,
      },
    },
  },
};

/** 3. 海外增长负责人 */
const growthLead: ResumeConfig = {
  avatar,
  profile: {
    name: '苏晴',
    email: 'suqing@example.com',
    mobile: '137****6620',
    github: 'https://github.com/suqing-growth',
    workExpYear: '7 年',
    workPlace: '杭州',
    positionTitle: '海外增长负责人',
  },
  educationList: [
    { edu_time: ['2014.09', '2018.06'], school: '某某大学', major: '国际贸易', academic_degree: '本科' },
  ],
  awardList: [
    { award_info: '年度增长突破奖', award_time: '2025' },
    { award_info: 'TikTok Shop 优秀合作伙伴', award_time: '2024' },
  ],
  workExpList: [
    {
      company_name: '海屿电商',
      department_name: 'DTC 品牌事业部',
      work_time: ['2022.04', '至今'],
      work_desc: `1. 从 0 到 1 搭建 TikTok Shop 与独立站增长体系，3 年 GMV 增长 12 倍\n2. 负责欧美市场投放策略，ROAS 由 1.8 提升至 3.4\n3. 搭建增长数据中台，实现渠道归因与 LTV 分析`,
    },
    {
      company_name: '远航网络',
      department_name: '海外业务部',
      work_time: ['2019.03', '2022.03'],
      work_desc: `1. 负责 Facebook / Google 渠道投放，月均预算 200 万+\n2. 主导落地页 A/B 测试体系，转化率提升 45%`,
    },
  ],
  skillList: [
    { skill_name: 'Meta Ads / TikTok Ads', skill_desc: '海外投放策略', skill_level: 92 },
    { skill_name: 'Google Analytics / GA4', skill_desc: '数据分析与归因', skill_level: 88 },
    { skill_name: 'SQL / Python', skill_desc: '数据建模与自动化', skill_level: 80 },
    { skill_name: 'A/B Testing', skill_desc: '转化率优化', skill_level: 90 },
    { skill_name: 'Shopify / 独立站', skill_desc: '建站与运营', skill_level: 86 },
  ],
  projectList: [
    {
      project_name: 'TikTok Shop 冷启动',
      project_role: '项目负责人',
      project_time: '2022.06 - 2023.05',
      project_desc: '面向东南亚市场的新渠道从 0 到 1 搭建。',
      project_content: `1. 6 个月实现单月 GMV 破千万，ROI 稳定在 3.0 以上\n2. 建立达人合作矩阵，签约达人 300+，内容曝光 2 亿+\n3. 搭建本地化选品与履约流程，退货率控制在 4% 以内`,
    },
    {
      project_name: '独立站转化率优化',
      project_role: '增长负责人',
      project_time: '2024.01 - 2025.06',
      project_desc: '欧美 DTC 独立站的端到端转化提升项目。',
      project_content: `1. 重构首页与结账流程，CVR 由 1.2% 提升至 3.1%\n2. 建立 200+ A/B 实验机制，沉淀可复用组件库\n3. 引入 LTV 分层运营，复购率提升 28%`,
    },
  ],
  workList: [],
  aboutme: {
    aboutme_desc: `🌱 7 年海外增长经验，专注 DTC 品牌与内容电商\n从 0 到 1 搭建 TikTok Shop 与独立站体系，3 年 GMV 增长 12 倍\n数据驱动，擅长投放优化、转化率提升与渠道归因`,
  },
  locales: {
    en_US: {
      profile: {
        name: 'Su Qing',
        email: 'suqing@example.com',
        mobile: '137****6620',
        github: 'https://github.com/suqing-growth',
        workExpYear: '7 years',
        workPlace: 'Hangzhou, China',
        positionTitle: 'Head of Overseas Growth',
      },
      educationList: [
        { edu_time: ['2014.09', '2018.06'], school: 'A Key University', major: 'International Trade', academic_degree: 'B.E.' },
      ],
      awardList: [
        { award_info: 'Annual Growth Breakthrough Award', award_time: '2025' },
        { award_info: 'TikTok Shop Outstanding Partner', award_time: '2024' },
      ],
      workExpList: [
        {
          company_name: 'Haiyu E-commerce',
          department_name: 'DTC Brand Division',
          work_time: ['2022.04', 'Present'],
          work_desc: `1. Built TikTok Shop and DTC growth from zero, GMV up 12x in 3 years\n2. Owned EU/US media strategy, improving ROAS from 1.8 to 3.4\n3. Built growth data platform for attribution and LTV analysis`,
        },
        {
          company_name: 'Far Sail Network',
          department_name: 'Overseas Business',
          work_time: ['2019.03', '2022.03'],
          work_desc: `1. Managed Facebook / Google campaigns with $2M+ monthly budget\n2. Led landing-page A/B testing, lifting conversion by 45%`,
        },
      ],
      skillList: [
        { skill_name: 'Meta / TikTok Ads', skill_desc: 'Media strategy', skill_level: 92 },
        { skill_name: 'Google Analytics / GA4', skill_desc: 'Analytics & attribution', skill_level: 88 },
        { skill_name: 'SQL / Python', skill_desc: 'Data modeling', skill_level: 80 },
        { skill_name: 'A/B Testing', skill_desc: 'CRO', skill_level: 90 },
        { skill_name: 'Shopify / DTC', skill_desc: 'Site & operations', skill_level: 86 },
      ],
      projectList: [
        {
          project_name: 'TikTok Shop Launch',
          project_role: 'Project Lead',
          project_time: '2022.06 - 2023.05',
          project_desc: 'Zero-to-one launch of a new channel in Southeast Asia.',
          project_content: `1. Reached 10M+ monthly GMV in 6 months at 3.0+ ROI\n2. Built 300+ creator network with 200M+ content impressions\n3. Localized selection and fulfillment, return rate under 4%`,
        },
        {
          project_name: 'DTC Conversion Optimization',
          project_role: 'Growth Lead',
          project_time: '2024.01 - 2025.06',
          project_desc: 'End-to-end conversion improvement for EU/US DTC site.',
          project_content: `1. Redesigned homepage and checkout, CVR 1.2% → 3.1%\n2. Ran 200+ A/B tests with reusable component library\n3. LTV-based segmentation lifted repeat purchase by 28%`,
        },
      ],
      aboutme: {
        aboutme_desc: `🌱 7 years in overseas growth, focused on DTC brands and social commerce\nBuilt TikTok Shop and DTC operations from zero with 12x GMV growth\nData-driven expert in media buying, CRO and attribution`,
      },
    },
  },
};

/** 4. IC 验证工程师 */
const icEngineer: ResumeConfig = {
  avatar,
  profile: {
    name: '赵珩',
    email: 'zhaoheng@example.com',
    mobile: '136****9043',
    github: 'https://github.com/zhaoheng-ic',
    workExpYear: '5 年',
    workPlace: '上海',
    positionTitle: 'SoC 验证工程师',
  },
  educationList: [
    { edu_time: ['2018.09', '2021.06'], school: '某某大学', major: '微电子科学与工程', academic_degree: '硕士' },
    { edu_time: ['2014.09', '2018.06'], school: '某某大学', major: '电子信息工程', academic_degree: '本科' },
  ],
  awardList: [
    { award_info: '芯片一次流片成功 团队核心成员', award_time: '2025' },
    { award_info: '验证方法学创新奖', award_time: '2023' },
  ],
  workExpList: [
    {
      company_name: '芯澜半导体',
      department_name: '芯片验证部',
      work_time: ['2022.02', '至今'],
      work_desc: `1. 负责车规 MCU 与低功耗 SoC 的 UVM 验证环境建设，支撑 2 颗芯片一次流片成功\n2. 主导验证平台复用性改造，环境搭建周期缩短 40%\n3. 建立覆盖率收敛流程，功能覆盖率稳定达到 100%`,
    },
    {
      company_name: '微核科技',
      department_name: '设计验证部',
      work_time: ['2021.07', '2022.01'],
      work_desc: `1. 参与图像信号处理 IP 的模块级验证\n2. 负责回归测试与覆盖率分析自动化脚本开发`,
    },
  ],
  skillList: [
    { skill_name: 'SystemVerilog / UVM', skill_desc: '验证环境搭建', skill_level: 92 },
    { skill_name: 'Verilog HDL', skill_desc: 'RTL 理解与调试', skill_level: 88 },
    { skill_name: 'Python / Perl', skill_desc: '验证脚本自动化', skill_level: 85 },
    { skill_name: 'VCS / Verdi', skill_desc: '仿真与调试', skill_level: 90 },
    { skill_name: '覆盖率收敛', skill_desc: '功能/代码覆盖率', skill_level: 88 },
  ],
  projectList: [
    {
      project_name: '车规 MCU UVM 验证平台',
      project_role: '验证负责人',
      project_time: '2022.06 - 2024.08',
      project_desc: '面向 ASIL-B 车规 MCU 的模块级与系统级验证环境。',
      project_content: `1. 搭建可复用 UVM 验证平台，覆盖 12 个 IP 模块\n2. 实现寄存器自动模型生成，验证环境搭建周期缩短 40%\n3. 支撑芯片一次流片成功，功能覆盖率 100%`,
    },
    {
      project_name: '低功耗 SoC 数模混仿验证',
      project_role: '核心开发',
      project_time: '2024.02 - 2025.05',
      project_desc: '面向 IoT 场景的低功耗 SoC 混合信号验证。',
      project_content: `1. 建立数模混合仿真流程，解决跨域时序对齐问题\n2. 完成 8 种低功耗模式的场景验证，检出 5 个关键缺陷\n3. 回归测试自动化，单次全量回归时间由 18h 缩短至 6h`,
    },
  ],
  workList: [],
  aboutme: {
    aboutme_desc: `🌱 5 年 IC 验证经验，专注 UVM 验证平台与 SoC 系统级验证\n支撑 2 颗芯片一次流片成功，熟悉车规与低功耗场景\n擅长验证方法学与自动化，提升团队效率`,
  },
  locales: {
    en_US: {
      profile: {
        name: 'Zhao Heng',
        email: 'zhaoheng@example.com',
        mobile: '136****9043',
        github: 'https://github.com/zhaoheng-ic',
        workExpYear: '5 years',
        workPlace: 'Shanghai, China',
        positionTitle: 'SoC Verification Engineer',
      },
      educationList: [
        { edu_time: ['2018.09', '2021.06'], school: 'A Top-100 University', major: 'Microelectronics', academic_degree: 'M.S.' },
        { edu_time: ['2014.09', '2018.06'], school: 'A Key University', major: 'Electronic Engineering', academic_degree: 'B.E.' },
      ],
      awardList: [
        { award_info: 'Core member: first-pass silicon success', award_time: '2025' },
        { award_info: 'Verification Methodology Innovation Award', award_time: '2023' },
      ],
      workExpList: [
        {
          company_name: 'Xinlan Semiconductor',
          department_name: 'IC Verification Dept.',
          work_time: ['2022.02', 'Present'],
          work_desc: `1. Built UVM environments for automotive MCU and low-power SoC, enabling first-pass silicon on 2 chips\n2. Led platform reuse redesign, cutting environment setup time by 40%\n3. Established coverage closure flow with 100% functional coverage`,
        },
        {
          company_name: 'Weihe Technology',
          department_name: 'Design Verification',
          work_time: ['2021.07', '2022.01'],
          work_desc: `1. Verified ISP blocks at module level\n2. Automated regression and coverage analysis scripts`,
        },
      ],
      skillList: [
        { skill_name: 'SystemVerilog / UVM', skill_desc: 'Verification environment', skill_level: 92 },
        { skill_name: 'Verilog HDL', skill_desc: 'RTL debug', skill_level: 88 },
        { skill_name: 'Python / Perl', skill_desc: 'Verification automation', skill_level: 85 },
        { skill_name: 'VCS / Verdi', skill_desc: 'Simulation & debug', skill_level: 90 },
        { skill_name: 'Coverage Closure', skill_desc: 'Functional/code coverage', skill_level: 88 },
      ],
      projectList: [
        {
          project_name: 'Automotive MCU UVM Platform',
          project_role: 'Verification Lead',
          project_time: '2022.06 - 2024.08',
          project_desc: 'Module- and system-level verification for an ASIL-B automotive MCU.',
          project_content: `1. Built reusable UVM platform covering 12 IP blocks\n2. Automated register model generation, setup time down 40%\n3. Enabled first-pass silicon with 100% functional coverage`,
        },
        {
          project_name: 'Low-Power SoC Mixed-Signal Verification',
          project_role: 'Core Developer',
          project_time: '2024.02 - 2025.05',
          project_desc: 'Mixed-signal verification for an IoT low-power SoC.',
          project_content: `1. Built mixed-signal simulation flow solving cross-domain timing\n2. Verified 8 low-power modes and found 5 critical bugs\n3. Automated regression: full run 18h → 6h`,
        },
      ],
      aboutme: {
        aboutme_desc: `🌱 5 years in IC verification, focused on UVM platforms and SoC verification\nEnabled first-pass silicon on 2 chips, experienced in automotive and low-power\nExpert in verification methodology and automation`,
      },
    },
  },
};

/** 5. 医疗器械法规工程师 */
const medicalRA: ResumeConfig = {
  avatar,
  profile: {
    name: '周宁',
    email: 'zhouning@example.com',
    mobile: '135****5188',
    github: 'https://github.com/zhouning-ra',
    workExpYear: '6 年',
    workPlace: '苏州',
    positionTitle: '医疗器械法规事务（RA）工程师',
  },
  educationList: [
    { edu_time: ['2017.09', '2020.06'], school: '某某大学', major: '生物医学工程', academic_degree: '硕士' },
    { edu_time: ['2013.09', '2017.06'], school: '某某大学', major: '生物技术', academic_degree: '本科' },
  ],
  awardList: [
    { award_info: '三类植入器械注册获批 核心成员', award_time: '2025' },
    { award_info: '法规合规先进个人', award_time: '2023' },
  ],
  workExpList: [
    {
      company_name: '康域医疗',
      department_name: '注册事务部',
      work_time: ['2021.05', '至今'],
      work_desc: `1. 负责 3 个三类植入医疗器械的 NMPA 注册，2 项已获批上市\n2. 主导 EU MDR 技术文档体系建设，完成 CE 认证\n3. 建立产品全生命周期合规流程，覆盖设计变更与不良事件`,
    },
    {
      company_name: '博医器械',
      department_name: '质量法规部',
      work_time: ['2020.07', '2021.04'],
      work_desc: `1. 参与二类器械注册资料编写与体系考核\n2. 负责 ISO 13485 质量管理体系内审`,
    },
  ],
  skillList: [
    { skill_name: 'NMPA 注册法规', skill_desc: '三类器械注册流程', skill_level: 92 },
    { skill_name: 'ISO 13485', skill_desc: '质量管理体系', skill_level: 88 },
    { skill_name: 'EU MDR', skill_desc: '欧盟器械法规', skill_level: 84 },
    { skill_name: '临床试验管理', skill_desc: '方案设计与执行', skill_level: 80 },
    { skill_name: '风险管理', skill_desc: 'ISO 14971', skill_level: 86 },
  ],
  projectList: [
    {
      project_name: '三类植入器械 NMPA 注册',
      project_role: '注册负责人',
      project_time: '2021.08 - 2025.03',
      project_desc: '面向骨科植入器械的注册申报与审评沟通。',
      project_content: `1. 完成 2 个产品注册获批，1 个进入 Innovation 通道\n2. 统筹临床评价、体系核查与技术审评，累计发补答复 200+ 条\n3. 建立注册资料模板库，申报周期缩短 3 个月`,
    },
    {
      project_name: 'EU MDR 技术文档体系建设',
      project_role: '核心成员',
      project_time: '2023.06 - 2024.12',
      project_desc: '面向欧盟市场的 CE 认证与技术文档升级。',
      project_content: `1. 按 MDR 要求重建 CSDT，完成公告机构审核\n2. 建立 PMS/PMCF 体系，满足上市后监督要求\n3. 完成 4 个产品的 CE 认证，覆盖骨科与微创器械`,
    },
  ],
  workList: [],
  aboutme: {
    aboutme_desc: `🌱 6 年医疗器械法规事务经验，专注三类植入器械与欧盟 MDR\n主导 2 个三类产品获批上市，熟悉 NMPA 全流程与发补应对\n兼具质量管理与临床评价能力，合规落地能力强`,
  },
  locales: {
    en_US: {
      profile: {
        name: 'Zhou Ning',
        email: 'zhouning@example.com',
        mobile: '135****5188',
        github: 'https://github.com/zhouning-ra',
        workExpYear: '6 years',
        workPlace: 'Suzhou, China',
        positionTitle: 'Regulatory Affairs Engineer',
      },
      educationList: [
        { edu_time: ['2017.09', '2020.06'], school: 'A Key University', major: 'Biomedical Engineering', academic_degree: 'M.S.' },
        { edu_time: ['2013.09', '2017.06'], school: 'A Key University', major: 'Biotechnology', academic_degree: 'B.S.' },
      ],
      awardList: [
        { award_info: 'Core member: Class III implant approval', award_time: '2025' },
        { award_info: 'Compliance Excellence Award', award_time: '2023' },
      ],
      workExpList: [
        {
          company_name: 'Kangyu Medical',
          department_name: 'Regulatory Affairs',
          work_time: ['2021.05', 'Present'],
          work_desc: `1. Managed NMPA registration for 3 Class III implants, 2 approved\n2. Led EU MDR technical documentation and CE certification\n3. Built life-cycle compliance process covering design changes and vigilance`,
        },
        {
          company_name: 'Boyi Medical Devices',
          department_name: 'Quality & RA',
          work_time: ['2020.07', '2021.04'],
          work_desc: `1. Prepared Class II registration dossiers and supported QMS inspection\n2. Performed ISO 13485 internal audits`,
        },
      ],
      skillList: [
        { skill_name: 'NMPA Regulations', skill_desc: 'Class III registration', skill_level: 92 },
        { skill_name: 'ISO 13485', skill_desc: 'Quality management', skill_level: 88 },
        { skill_name: 'EU MDR', skill_desc: 'EU device regulation', skill_level: 84 },
        { skill_name: 'Clinical Trials', skill_desc: 'Protocol & execution', skill_level: 80 },
        { skill_name: 'Risk Management', skill_desc: 'ISO 14971', skill_level: 86 },
      ],
      projectList: [
        {
          project_name: 'Class III Implant NMPA Registration',
          project_role: 'RA Lead',
          project_time: '2021.08 - 2025.03',
          project_desc: 'Registration and review communication for orthopedic implants.',
          project_content: `1. Achieved 2 approvals, 1 entered innovation pathway\n2. Coordinated clinical evaluation and QMS inspection, 200+ deficiency responses\n3. Built dossier template library, shortening cycle by 3 months`,
        },
        {
          project_name: 'EU MDR Technical Documentation',
          project_role: 'Core Member',
          project_time: '2023.06 - 2024.12',
          project_desc: 'CE certification and documentation upgrade for EU market.',
          project_content: `1. Rebuilt CSDT per MDR and passed notified-body audit\n2. Established PMS/PMCF system for post-market surveillance\n3. Completed CE certification for 4 products`,
        },
      ],
      aboutme: {
        aboutme_desc: `🌱 6 years in medical device RA, focused on Class III implants and EU MDR\nLed 2 Class III products to market, expert in NMPA process and deficiency response\nCombines QMS and clinical evaluation skills for compliant launch`,
      },
    },
  },
};

export const SAMPLE_RESUMES: SampleResume[] = [
  {
    id: 'ai',
    name: 'AI 应用工程师',
    industry: '人工智能',
    salary: '28–40K',
    template: 'template1',
    data: aiEngineer,
  },
  {
    id: 'battery',
    name: '储能 BMS 工程师',
    industry: '新能源',
    salary: '25–38K',
    template: 'template6',
    data: batteryEngineer,
  },
  {
    id: 'growth',
    name: '海外增长负责人',
    industry: '跨境电商',
    salary: '22–35K',
    template: 'template4',
    data: growthLead,
  },
  {
    id: 'ic',
    name: 'SoC 验证工程师',
    industry: '半导体',
    salary: '25–40K',
    template: 'template5',
    data: icEngineer,
  },
  {
    id: 'medical',
    name: '医疗器械法规工程师',
    industry: '医疗健康',
    salary: '20–30K',
    template: 'template7',
    data: medicalRA,
  },
];

export const DEFAULT_SAMPLE_ID = 'ai';

export function findSample(id: string): SampleResume {
  return SAMPLE_RESUMES.find(s => s.id === id) ?? SAMPLE_RESUMES[0];
}
