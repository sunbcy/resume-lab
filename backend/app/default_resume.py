"""默认（示例）简历数据，与前端 SAMPLE_RESUMES 中 id='ai' 保持一致。

注意：首页展示优先走前端内置的 5 个示例模板（见 frontend/src/config/sampleResumes.ts），
本文件仅服务于 GET /api/resume/default 的直接调用，保持为默认的 AI 应用工程师示例。
所有人物/公司均为虚构，仅用于产品演示。
"""

DEFAULT_RESUME = {
    "avatar": {"src": None, "hidden": False, "shape": "circle"},
    "profile": {
        "name": "陈默",
        "email": "chenmo@example.com",
        "mobile": "138****2046",
        "github": "https://github.com/chenmo-ai",
        "workExpYear": "5 年",
        "workPlace": "北京",
        "positionTitle": "大模型应用工程师",
    },
    "educationList": [
        {
            "edu_time": ["2018.09", "2021.06"],
            "school": "某某大学",
            "major": "计算机技术",
            "academic_degree": "硕士",
        },
        {
            "edu_time": ["2014.09", "2018.06"],
            "school": "某某大学",
            "major": "软件工程",
            "academic_degree": "本科",
        },
    ],
    "awardList": [
        {"award_info": "公司年度技术突破奖", "award_time": "2025"},
        {"award_info": "大模型应用创新大赛 一等奖", "award_time": "2024"},
    ],
    "workExpList": [
        {
            "company_name": "星澜智能",
            "department_name": "AI 应用部",
            "work_time": ["2023.07", "至今"],
            "work_desc": (
                "1. 负责企业知识库 RAG 系统从 0 到 1 建设，召回准确率由 62% 提升至 89%\n"
                "2. 主导多轮客服 Agent 落地，人工转接率下降 40%，日均处理对话 2 万+\n"
                "3. 搭建 LLM 应用评测体系，覆盖幻觉率、响应时延、成本等 12 项指标"
            ),
        },
        {
            "company_name": "云启科技",
            "department_name": "算法部",
            "work_time": ["2021.07", "2023.06"],
            "work_desc": (
                "1. 负责 NLP 文本分类与信息抽取模型研发，线上准确率 91%\n"
                "2. 参与智能搜索系统建设，负责 query 理解与召回排序优化"
            ),
        },
    ],
    "skillList": [
        {"skill_name": "Python", "skill_desc": "5 年工程经验", "skill_level": 92},
        {"skill_name": "LangChain / LlamaIndex", "skill_desc": "大模型应用编排", "skill_level": 88},
        {"skill_name": "RAG / 向量数据库", "skill_desc": "混合检索与重排序", "skill_level": 90},
        {"skill_name": "LoRA / QLoRA 微调", "skill_desc": "领域模型适配", "skill_level": 82},
        {"skill_name": "Docker / Kubernetes", "skill_desc": "服务化部署", "skill_level": 80},
    ],
    "projectList": [
        {
            "project_name": "企业知识库 RAG 平台",
            "project_role": "技术负责人",
            "project_time": "2024.03 - 2025.02",
            "project_desc": "面向内部 2000+ 员工的知识问答系统，覆盖产品文档、工单与会议纪要。",
            "project_content": (
                "1. 设计 BM25 + 向量混合检索与重排序方案，召回准确率 62% → 89%\n"
                "2. 引入 RAGAS 自动评测，幻觉率降至 3%，答案可溯源\n"
                "3. 完成服务化部署，峰值 QPS 120，P95 时延 1.4s"
            ),
        },
        {
            "project_name": "多轮客服 Agent",
            "project_role": "核心开发",
            "project_time": "2023.08 - 2024.02",
            "project_desc": "基于 Function Calling 的多轮对话系统，对接订单、退款、工单等 8 个业务系统。",
            "project_content": (
                "1. 设计意图识别 + 槽位填充 + 工具调用链路，人工转接率下降 40%\n"
                "2. 引入对话记忆压缩，长对话成功率提升至 94%\n"
                "3. 日均处理对话 2 万+，平均响应 1.2s"
            ),
        },
    ],
    "workList": [],
    "aboutme": {
        "aboutme_desc": (
            "🌱 5 年 AI 应用研发经验，专注大模型落地与 RAG 系统建设\n"
            "主导企业知识库、智能客服等核心项目，具备可量化业务结果\n"
            "熟悉从模型微调、检索优化到服务化部署的完整链路"
        )
    },
    "locales": {
        "en_US": {
            "profile": {
                "name": "Chen Mo",
                "email": "chenmo@example.com",
                "mobile": "138****2046",
                "github": "https://github.com/chenmo-ai",
                "workExpYear": "5 years",
                "workPlace": "Beijing, China",
                "positionTitle": "LLM Application Engineer",
            },
            "educationList": [
                {
                    "edu_time": ["2018.09", "2021.06"],
                    "school": "A Top-5 University",
                    "major": "Computer Technology",
                    "academic_degree": "M.S.",
                },
                {
                    "edu_time": ["2014.09", "2018.06"],
                    "school": "A Top-100 University",
                    "major": "Software Engineering",
                    "academic_degree": "B.E.",
                },
            ],
            "awardList": [
                {"award_info": "Annual Technical Breakthrough Award", "award_time": "2025"},
                {"award_info": "First Prize, LLM Application Innovation Contest", "award_time": "2024"},
            ],
            "workExpList": [
                {
                    "company_name": "Xinglan AI",
                    "department_name": "AI Application Dept.",
                    "work_time": ["2023.07", "Present"],
                    "work_desc": (
                        "1. Built enterprise knowledge-base RAG system from scratch, improving recall accuracy from 62% to 89%\n"
                        "2. Led multi-turn customer-service Agent, reducing human handoff rate by 40% with 20K+ daily conversations\n"
                        "3. Built LLM evaluation framework covering 12 metrics including hallucination, latency and cost"
                    ),
                },
                {
                    "company_name": "Yunqi Tech",
                    "department_name": "Algorithm Dept.",
                    "work_time": ["2021.07", "2023.06"],
                    "work_desc": (
                        "1. Developed NLP classification and information-extraction models with 91% online accuracy\n"
                        "2. Optimized query understanding and ranking for a smart search system"
                    ),
                },
            ],
            "skillList": [
                {"skill_name": "Python", "skill_desc": "5 years of engineering", "skill_level": 92},
                {"skill_name": "LangChain / LlamaIndex", "skill_desc": "LLM orchestration", "skill_level": 88},
                {"skill_name": "RAG / Vector DB", "skill_desc": "Hybrid retrieval & reranking", "skill_level": 90},
                {"skill_name": "LoRA / QLoRA", "skill_desc": "Domain adaptation", "skill_level": 82},
                {"skill_name": "Docker / Kubernetes", "skill_desc": "Service deployment", "skill_level": 80},
            ],
            "projectList": [
                {
                    "project_name": "Enterprise Knowledge-Base RAG Platform",
                    "project_role": "Tech Lead",
                    "project_time": "2024.03 - 2025.02",
                    "project_desc": "Knowledge Q&A for 2,000+ employees across docs, tickets and meeting notes.",
                    "project_content": (
                        "1. Designed BM25 + vector hybrid retrieval with reranking, recall 62% → 89%\n"
                        "2. Introduced RAGAS evaluation, hallucination down to 3% with traceable sources\n"
                        "3. Shipped as a service: 120 peak QPS, 1.4s P95 latency"
                    ),
                },
                {
                    "project_name": "Multi-turn Customer Service Agent",
                    "project_role": "Core Developer",
                    "project_time": "2023.08 - 2024.02",
                    "project_desc": "Function-calling dialog system integrated with 8 business systems.",
                    "project_content": (
                        "1. Built intent + slot-filling + tool-call pipeline, handoff rate down 40%\n"
                        "2. Added memory compression, long-dialog success rate up to 94%\n"
                        "3. 20K+ daily conversations at 1.2s average response"
                    ),
                },
            ],
            "aboutme": {
                "aboutme_desc": (
                    "🌱 5 years in AI application development, focused on LLM products and RAG systems\n"
                    "Led core projects with measurable business outcomes\n"
                    "Full-stack knowledge from model tuning and retrieval to production deployment"
                )
            },
        }
    },
}

DEFAULT_THEME = {"color": "#2f5785", "tagColor": "#8bc34a"}
