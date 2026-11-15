# 🧾 Resume Generator（简历生成器）

> 一个由「GitHub 仓库中的 `resume.json`」驱动的在线简历生成器：支持在线预览 / 编辑 / 导出 PDF，内置多套模板、自定义主题色、自定义模块标题与中英文国际化。

由原 Gatsby + React + AntD + Less 项目重构而来，技术栈升级为：

- **前端**：Vue 3（`<script setup>` Composition API）+ TypeScript + Vite 5 + TailwindCSS 3.4
- **后端**：FastAPI（Python）+ Uvicorn + httpx + Pydantic 2

在线预览 / 编辑 / 导出 PDF 的能力与原项目保持一致，并新增了**基于 localStorage 的本地版本管理**。

---

## ✨ 功能特性

- **3 套简历模板**：`template1`（默认单页）/ `template2`（简约）/ `template3`（多页卡片），可随时切换。
- **在线编辑**：编辑模式下可切换模板、调整主题色、编辑各模块（新增 / 删除 / **拖拽排序**）。
- **自定义主题色**：实时调整主色与标签色，导出时一并保存。
- **中英文国际化**：内置 `zh_CN` / `en_US`，远程数据可按语言深合并覆盖。
- **本地草稿自动缓存**：编辑内容按 `user` 自动缓存到 `localStorage`（节流 5s 落盘）。
- **🆕 历史版本（本地版本管理）**：编辑模式下左侧「历史版本」面板，可将当前简历**保存为新版本**（命名 + 备注），并支持**恢复 / 置顶 / 删除**，数据隔离存储在 `localStorage`（按 GitHub 用户名隔离）。
- **头像与技能评分**：头像支持 `src` / `shape` / `size` / `hidden`；技能采用星级评分。
- **导出与分享**：复制配置、下载 JSON、导入 JSON、**PDF 下载**（浏览器打印）。
- **🆕 AI 简历分析**：编辑菜单「AI 分析」打开抽屉，可粘贴招聘 JD、指定目标岗位 / 行业 / 城市 / 时间窗，输出整体评价、行业情报（实时检索）、问题清单、术语规范、**字段级 diff 改写建议**与对齐 JD 的学习计划；改写可逐条勾选「一键应用」，应用前自动保存历史版本以便回滚，结果可导出 Markdown。
- **🆕 AI 分析记录**：每次分析完成自动存档，左侧「AI 分析记录」页签按时间戳列出，可随时重新打开逐条应用改写、恢复当时简历、另存为历史版本或导出 JSON 备份。

---

## 🛠 技术栈

| 层 | 技术 | 版本 |
| -- | ---- | ---- |
| 前端框架 | Vue 3 | `^3.4.38` |
| 语言 | TypeScript | `^5.5.4` |
| 构建 | Vite | `^5.4.3` |
| 样式 | TailwindCSS | `3.4.17` |
| 类型检查 | vue-tsc | `2.1.6` |
| 后端 | FastAPI | `0.112.0` |
| ASGI 服务 | Uvicorn | `0.30.5` |
| HTTP 客户端 | httpx | `0.27.0` |
| 数据校验 | Pydantic | `2.8.2` |

前端状态层为自建 `composables`（非 Pinia），核心为单例 `useResumeStore`。

---

## 📁 目录结构

```
resume/
├── backend/                 # FastAPI 后端
│   └── app/
│       ├── main.py          # 应用入口（CORS + 路由挂载）
│       ├── routers.py       # /api/resume 等路由
│       ├── services.py      # GitHub 抓取 / 缓存 / locale 合并
│       ├── config.py        # 常量配置
│       └── default_resume.py# 默认简历数据
├── frontend/                # Vue3 前端
│   └── src/
│       ├── composables/     # 状态层（核心）
│       │   ├── useResumeStore.ts   # 简历全局状态（单例）
│       │   ├── useI18n.ts          # 国际化
│       │   ├── useTheme.ts         # 主题色 → CSS 变量
│       │   ├── useQuery.ts         # URL 参数
│       │   ├── useToast.ts         # 轻量消息提示
│       │   └── useDragSort.ts      # 原生 HTML5 拖拽排序
│       ├── components/
│       │   ├── templates/          # 三套简历模板
│       │   ├── editor/             # 工具栏 / 动态表单 / 历史版本面板
│       │   └── ui/                 # 基础组件（Drawer / Toast）
│       ├── config/          # 模块定义 / 表单 schema / 默认数据
│       ├── locales/         # zh_CN / en_US
│       ├── types/           # TS 类型定义
│       └── utils/           # 存储 / 导出 / 深合并
├── run.sh                   # 一键运行脚本
└── README.md
```

---

## 🚀 快速开始

### 前置依赖

- **Node.js** ≥ 18（前端）
- **Yarn**（前端包管理，`npm i -g yarn`）
- **Python** ≥ 3.10（后端）
- **Git**

### 方式一：一键脚本（推荐）

```bash
./run.sh setup     # 首次：安装前后端依赖（创建 venv + yarn install）
./run.sh dev       # 同时启动后端(8000) + 前端(5173)
./run.sh status    # 查看运行状态
./run.sh logs      # 实时查看日志（Ctrl+C 退出）
./run.sh stop      # 停止所有服务
./stop.sh          # 彻底停止前后端（含 uvicorn reload 子进程 / esbuild，默认不碰 Ollama）
./run.sh build     # 前端类型检查 + 生产构建
./run.sh clean     # 清理 venv / node_modules / dist / 日志
```

脚本把日志写到 `.logs/`，PID 记录在同目录；端口占用时会自动跳过并提示。

> `./stop.sh` 会按 PID 文件 + 监听端口 + 项目路径精确收集进程，并递归清理子进程，避免残留 `uvicorn --reload` 子进程或 `esbuild`。常用参数：`--status`（只查看不停止）、`--backend` / `--frontend`（只停一侧）、`--force`（直接 KILL）、`--ollama`（连本机 Ollama 一起停，**默认不启用**，因为 AI 分析依赖它）。

### 方式二：手动启动

**后端**

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**前端**

```bash
cd frontend
yarn install
yarn dev          # http://localhost:5173
yarn build        # 类型检查 + 构建到 dist/
```

> ⚠️ 若当前 shell 设置了 `NODE_ENV=production`，`yarn install` 会跳过 devDependencies，请使用 `NODE_ENV=development yarn install`。

前端通过 Vite proxy 将 `/api` 转发到 `http://127.0.0.1:8000`。

---

## 🧩 数据流与架构

```
┌────────────┐   编辑/预览    ┌──────────────────┐
│  浏览器     │ ───────────▶ │  Vue 前端 (SPA)   │
│ (localStorage│              └────────┬─────────┘
│  草稿+版本) │                       │ /api/* (dev proxy)
└────────────┘                        ▼
                              ┌──────────────────┐
                              │ FastAPI 后端      │
                              │ 代理+缓存+合并     │
                              └────────┬─────────┘
                                       │ httpx
                                       ▼
                              ┌──────────────────┐
                              │ GitHub resume.json│
                              │ {user}/{user}     │
                              └──────────────────┘
```

- **默认账号**：未传 `?user` 时默认 `sunbcy`，读取其同名仓库 `{user}/{user}` 的 `resume.json`。
- **后端代理**：FastAPI 负责抓取 GitHub + 服务端缓存（`CACHE_TTL=300s`）+ locale 合并。
- **降级策略**：后端不可用时，前端直接请求 `raw.githubusercontent.com`（`api/resume.ts`）。
- **本地优先**：编辑内容按 `user` 自动缓存到 `localStorage`，刷新不丢；历史版本同样以 `user` 为键隔离存储。

---

## 🌐 API 参考

| 方法 | 路径 | 说明 |
| ---- | ---- | ---- |
| GET  | `/api/health` | 健康检查 |
| GET  | `/api/resume?user=&branch=&lang=` | 拉取 GitHub `resume.json` 并按语言合并 |
| GET  | `/api/resume/default?lang=` | 内置默认模板数据 |
| POST | `/api/cache/clear` | 清空服务端缓存 |
| GET  | `/api/ai/status` | AI 服务配置状态（不返回 key） |
| POST | `/api/ai/review` | AI 分析简历，返回字段级 diff / 术语表 / 学习计划 |

> 后端除「代理 + 缓存 + 国际化合并」外，还可选提供 AI 分析能力。不启动后端时前端会自动降级为直连 `raw.githubusercontent.com`（AI 功能不可用）。

---

## 🤖 AI 分析（可选配置）

AI 能力需要配置一个 **OpenAI 兼容**的模型服务。本机已创建 `backend/.env`（被 git 忽略），当前指向本机 Ollama：

```dotenv
# 当前：本机 Ollama
AI_BASE_URL=http://127.0.0.1:11434/v1
AI_MODEL=qwen3.8:27b-ctx64k
AI_API_KEY=ollama          # Ollama 不校验，占位即可，但后端要求非空
AI_TIMEOUT=600             # 本地 27B 生成结构化长 JSON 实测约 3 分钟
AI_NO_THINK=true           # Qwen3 是推理模型，加 /no_think 关闭思考（实测 210s -> 169s）

# 未来切换 DeepSeek 时改成：
# AI_BASE_URL=https://api.deepseek.com/v1
# AI_MODEL=deepseek-chat
# AI_API_KEY=sk-xxx
# AI_TIMEOUT=120
# AI_NO_THINK=false

SEARCH_PROVIDER=auto       # 填了 TAVILY_API_KEY 自动启用实时检索，否则自动关闭
TAVILY_API_KEY=
```

也可指向通义、Moonshot、混元等兼容端点；模型名用 `ollama list` 查看（本机有多个 27B 变体）。**修改 `.env` 后需完整重启后端**（`./run.sh stop && ./run.sh dev`），环境变量在进程启动时读取。未配置时抽屉会给出提示且按钮禁用。

> 代理说明：后端会自动移除 `ALL_PROXY` 中的 socks 形式（缺少 `socksio` 时 httpx 会全局失败），本地回环地址始终直连，远程服务沿用 `HTTP_PROXY` / `HTTPS_PROXY`。
>
> 实时检索：`auto` 模式下填入 `TAVILY_API_KEY` 即自动启用；本机实测 DuckDuckGo 不可达，故不默认使用 `ddg`。未启用时分析结果顶部会给出 warning，并基于模型通用知识继续。
>
> 性能：本机 `qwen3.8:27b-ctx64k` 生成一份完整分析约需 2–3 分钟，分析期间可点「取消分析」。若嫌慢，把 `AI_MODEL` 换成 `qwen2.5:14b-instruct-q4_K_M`（非推理模型，快数倍），或只勾选一项分析能力；切到 DeepSeek API 后通常为秒级。

- **隐私**：发送前会打码手机号 / 邮箱、移除头像与多语言原始数据；请自行确认所用模型服务的数据政策。
- **安全边界**：只允许改写白名单内的文本字段（`profile` / `aboutme` / 各列表条目），不新增或删除条目，不改时间、评分等结构字段；diff 的 `before` 由服务端用真实值覆盖，应用时还会再次校验，避免覆盖分析期间的新编辑。
- **防编造**：含 `XX%` / `X年` / `待补充` 等占位符的改写建议会被后端过滤并给出 warning，避免把未核实的技术栈、年限、指标写进简历。
- **回滚**：点击「应用选中项」前自动保存名为 `AI 改写前备份` 的历史版本，可在左侧「历史版本」页签一键恢复。
- **自动存档**：分析完成即写入左侧「AI 分析记录」（含 diff、学习计划与当时简历快照），应用进度会回写，详见上文「AI 分析记录（自动存档）」。
- **检索降级**：实时检索失败或未配置时，返回 `warnings` 并继续用模型通用知识完成分析，不阻断主流程。
- **输出**：结果同时可导出 `resume-ai-review.md`（含行业来源、问题、改写前后对比、术语表、学习计划）。

### 常见问题：AI 分析失败 / JSON 解析报错

看到 `Expecting ',' delimiter` 之类的报错，说明本地模型输出了不合法 JSON。已内置三层防护，无需手动处理：

1. **端点侧约束**：`AI_JSON_MODE=true`（默认）时传入 `response_format: {"type":"json_object"}`（Ollama / DeepSeek 支持），并降低温度到 `0.1`；prompt 要求紧凑单行 JSON、字符串内换行用 `\n`、双引号转义、禁止尾随逗号，并限制各数组条数。端点若不支持 `response_format`，后端会自动去掉该参数重试。
2. **本地修复**：`backend/app/json_repair.py` 分阶段处理 Markdown 围栏、前后解释文字、尾随逗号、字符串内裸换行 / 未转义双引号、输出被截断导致括号未闭合等情况，尽量救回结构化结果。
3. **降级保留**：确实无法解析时不再返回 502，而是返回带 `warnings` 与 `rawText` 的结果；抽屉里可展开「查看模型原始输出」，该结果仍会自动存档，不会白等一次分析。诊断信息（错误位置与模型输出前 800 字）会写入 `.logs/backend.log`。

仍频繁出现时：只勾选一项分析能力（缩短输出）、换用对 JSON 更稳定的模型，或切到 DeepSeek API。

---

## 🎛 URL 参数

| 参数 | 说明 | 默认值 |
| ---- | ---- | ------ |
| `user` | GitHub 用户名（读取 `{user}/{user}` 仓库的 `resume.json`） | `sunbcy`（传 `?user=` 空值则使用内置模板） |
| `branch` | 分支名 | `master` |
| `template` | `template1` / `template2` / `template3` | `template1` |
| `mode` | `edit` 进入编辑模式 | 只读 |
| `lang` | `zh_CN` / `en_US` | `zh_CN` |

示例：`http://localhost:5173/?user=sunbcy&template=template1&mode=edit&lang=zh_CN`

---

## 📝 编辑与版本管理

### 进入编辑模式

顶部「编辑 / 预览」按钮，或 URL 加 `?mode=edit`。交互状态（`mode` / `lang`）会自动同步到地址栏，刷新后仍保持。

### 配置能力

- **配置抽屉**：切换模板、调整主题色、编辑各模块（新增 / 删除 / **拖拽排序**）。
- **模块标题自定义**：每个模块可单独改名，默认标题由 `config/titles.ts` + i18n 提供。
- **动态表单** `FormCreator`：按 `config/formSchema.ts` 渲染字段；长文本（如自我介绍）已做自适应高度、字数统计、emoji / 长链接友好显示。

### 历史版本（本地版本管理）

左侧页签栏包含「历史版本」与「AI 分析记录」两个竖直页签，**互斥展开**，再点当前页签即收起（偏好持久化）。历史版本面板默认常驻左侧：

- **保存当前为新版本**：填写版本名称（如「投递字节-春招终稿」）与可选备注，点击「保存版本」即把当前简历快照存入 `localStorage`（按 `user` 隔离）。
- **恢复**：将某版本回填到编辑区（不删除原版本）。
- **置顶 / 取消置顶**：把常用版本固定在列表顶部。
- **删除**：移除某版本。

所有版本数据仅存于浏览器本地，不上传服务器，适合做「多投递版本」比对与回滚。

### AI 分析记录（自动存档）

每次 AI 分析**完成后立即自动存档**，无需手动点击保存，避免刷新或故障后丢失刚生成的 diff 与学习计划。点击左侧「AI 分析记录」页签可按时间戳查看全部存档：

- **存档内容**：当次输入的 JD / 目标岗位 / 行业 / 城市 / 时间窗 / 勾选能力、完整分析结果（改写建议、问题清单、术语表、学习计划、来源）、**分析时的简历快照**、已应用的改写进度。
- **查看并应用改写**：把该次存档重新载入 AI 抽屉，diff 卡片照旧可逐条勾选应用；原文若已被改动会标记「原文已变更，跳过」，不会覆盖新编辑。应用后会额外保存一份「应用改写后」的简历快照。
- **恢复分析前 / 恢复应用后**：两个按钮分别回填「分析时（应用改写前）」与「应用改写后」的简历，语义不再含糊；恢复前都会自动备份当前内容。
- **存应用后版本 / 存分析时版本**：按钮随记录状态动态命名，明确告知将把哪个状态另存进「历史版本」。生成的版本名带 `· 应用后 (N 项)` / `· 分析时` 后缀，备注里也写明来源，历史列表中可直接区分；点「恢复」时的提示会带上版本名。
  - 旧记录（修复前生成、没有应用后快照）会退化为保存当前编辑区内容，在备注中标注，并自动为该记录补齐应用后快照，使「恢复应用后」也可用。
- **置顶 / 删除**：置顶记录不被条数上限（50 条）裁剪。
- **导出全部记录备份**：下载 `ai-analysis-records.json`，作为浏览器 `localStorage` 之外的兜底备份（清理浏览器数据 / 换设备时可迁移）。

记录按 `user` 隔离存于 `localStorage`，与历史版本一样不上传服务器。

---

### 额度与计费（P0 阶段）

AI 分析采用**免费 + 付费通行证**模式，由后端 `backend/app/quota.py` 用本地 SQLite 记账，无需引入数据库依赖：

- **免费额度**：同一身份 24 小时滚动窗口内 3 次；同一身份两次分析至少间隔 60 秒（防刷）。
- **24 小时通行证**：支付 / 兑换码核销后开通，有效期内默认 50 次上限（避免被脚本刷爆），优先级高于免费额度。
- **匿名身份（P0）**：未登录时按浏览器生成的 `X-Device-Id` 标识；清除浏览器数据可绕过——这是预期的弱化防刷，登录（P1）后绑定稳定账号即闭环。
- **本地开发模式**：未配置云端模型（`DEEPSEEK_API_KEY`）时后端走本机 Ollama 兜底，**不限制次数**（`/api/ai/quota` 返回 `unlimited: true`），仅供自用验证；接入云端模型后才真正按上述规则限次。
- **前端展示**：AI 抽屉顶部实时显示当前额度（剩余次数 / 通行证到期时间），额度耗尽时给出升级引导。
- **管理发券**：`POST /api/admin/grant-pass`（需 `ADMIN_TOKEN`）可发放 / 续期通行证，供 P1 支付回调与兑换码核销调用；未配置令牌时接口自动禁用。
- **数据落盘**：记账库位于 `backend/data/quota.db`（已在 `.gitignore` 中忽略），重启不丢；并发扣减在同事务内，避免超发。

---

## 📤 导出与分享

工具栏支持：复制配置（剪贴板）、保存简历（下载 JSON）、导入配置（上传 JSON）、**PDF 下载**（浏览器打印）。导出内容包含 `theme` 与多语言 `locales` 回填。

---

## 🚢 部署

### 前端（静态托管）

```bash
cd frontend
yarn build                # 产物输出到 frontend/dist
```

将 `dist/` 部署到任意静态托管（GitHub Pages / Vercel / Nginx / OSS 等）。若要直连 GitHub（不依赖后端），前端已内置降级逻辑。

### 后端（API 服务）

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
# 生产建议：gunicorn -k uvicorn.workers.UvicornWorker app.main:app -b 0.0.0.0:8000
```

部署后，前端通过环境变量或 `vite.config.ts` 的 `proxy` / 运行时配置将 `/api` 指向后端地址即可。

---

## ❓ 常见问题

- **`yarn install` 后运行报错 / devDependencies 缺失？** 多为 `NODE_ENV=production` 导致，使用 `NODE_ENV=development yarn install`。
- **端口被占用？** 执行 `./run.sh stop` 释放 8000 / 5173，脚本也会按端口兜底清理遗留进程。
- **后端起不来？** 查看 `./run.sh logs` 或 `backend/.venv` 是否创建成功；确认 `python3` ≥ 3.10。
- **数据从哪来？** 默认读取 `github.com/{user}/{user}` 仓库根目录的 `resume.json`；不存在时回退内置模板。

---

## 🚧 可优化项（TODO）

- **移动端拖拽**：`useDragSort` 为鼠标原生拖拽，触屏设备暂无法排序。
- **前后端数据双份维护**：默认简历数据在 `frontend/src/config/defaultResume.ts` 与 `backend/app/default_resume.py` 各一份，可考虑共享一份 schema。
- **无自动化测试**：目前仅有 `vue-tsc` 类型检查，缺单元 / 集成测试。
- **远程失败兜底** ✅ 已解决：只读模式远程失败时回退内置模板并提示。
- **头像 `size` 字段未生效** ✅ 已解决：三套模板均改为读取 `avatar.size`（默认 84px）。
- **PDF 打印分页** ✅ 已解决：统一模块容器，按模块 / 列表单条 `break-inside: avoid` 分块。

---

## 🔗 与原项目的对应关系

| 原项目 | 重构后 |
| ------ | ------ |
| `gatsby-config.js` / SSG | Vite SPA |
| React 类/函数组件 | Vue3 SFC + `<script setup>` |
| `helpers/customAssign` | `utils/customAssign.ts` + 后端 `services.deep_merge` |
| `helpers/fetch-resume` | `api/resume.ts` + FastAPI `/api/resume` |
| `datas/resume.ts` | `config/defaultResume.ts` + `backend/app/default_resume.py` |
| `MODULES` / `CONTENT_OF_MODULE` | `config/modules.ts` / `config/formSchema.ts` |
| `Drawer` + `FormCreator` | `editor/ConfigDrawer.vue` + `editor/FormCreator.vue` |
| AntD `Rate` / `Tag` / `message` | `SkillRate.vue` / Tailwind 标签 / `useToast` |
| react-dnd | 原生 HTML5 拖拽（`useDragSort`） |
| Less | TailwindCSS 3.4.17 |

---

## 📄 License

本项目仅供学习与交流使用，遵循仓库根目录 `LICENSE`（如未单独声明，默认按内部/个人项目处理）。
