"""AI 简历分析服务。

流程：脱敏裁剪简历 -> 可选实时行业检索 -> OpenAI 兼容 Chat Completions
-> 解析严格 JSON -> 校验并规范化为前端可应用的字段级 diff。

安全约束：
1. 手机号 / 邮箱打码，头像（可能是大体积 DataURL）不发送；
2. 改写只允许命中白名单里的文本字段，且只能改已存在的条目，不新增/删除；
3. diff 的 before 一律用服务端真实值覆盖，避免模型伪造原文。
"""

import json
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx

from . import config
from . import json_repair
from . import providers
from .providers import ProviderProfile

# 允许改写的对象型字段（不含联系方式 / 时间 / 结构字段）
OBJECT_FIELDS: Dict[str, set] = {
    "profile": {"name", "positionTitle", "workPlace", "workExpYear"},
    "aboutme": {"aboutme_desc"},
}

# 允许改写的列表型字段（不含 work_time / edu_time / skill_level，避免破坏数据格式）
LIST_FIELDS: Dict[str, set] = {
    "workExpList": {"company_name", "department_name", "work_desc"},
    "projectList": {
        "project_name",
        "project_role",
        "project_time",
        "project_desc",
        "project_content",
    },
    "educationList": {"school", "major", "academic_degree"},
    "skillList": {"skill_name", "skill_desc"},
    "awardList": {"award_info", "award_time"},
    "workList": {"work_name", "work_desc", "visit_link"},
}

MAX_REWRITES = 20
MAX_AFTER_LEN = 1200
MAX_TEXT_LEN = 400

_PATH_RE = re.compile(r"^([A-Za-z]+)(?:\[(\d+)\])?\.([A-Za-z_]+)$")
_TAG_RE = re.compile(r"<[^>]+>")
# 模型套模板时常见的编造占位符，命中即丢弃该条改写，避免假数据写进简历
_PLACEHOLDER_RE = re.compile(
    r"(?:X{2,}|X\s*年|待补充|占位符|placeholder|<[^>]{1,20}>)", re.I
)


def _is_local(url: str) -> bool:
    """本地模型服务（Ollama 等）必须直连，不能被环境代理转发"""
    host = (urlparse(url).hostname or "").lower()
    return host in ("localhost", "127.0.0.1", "::1")


def _clip(value: Any, limit: int = MAX_TEXT_LEN) -> str:
    return str(value if value is not None else "")[:limit]


def _mask(value: str) -> str:
    """手机号 / 邮箱打码，保留少量可辨识字符"""
    text = str(value or "")
    if len(text) < 5:
        return "***"
    return f"{text[:2]}***{text[-2:]}"


def sanitize_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """深拷贝并生成发送给模型的脱敏精简版简历"""
    data = json.loads(json.dumps(cfg, ensure_ascii=False))
    for key in ("locales", "avatar", "titleNameMap", "theme"):
        data.pop(key, None)

    profile = data.get("profile")
    if isinstance(profile, dict):
        for key in ("mobile", "email"):
            if profile.get(key):
                profile[key] = _mask(profile[key])

    return data


def get_value(cfg: Dict[str, Any], path: str) -> Optional[str]:
    """读取白名单字段的字符串值；非法/不存在的 path 返回 None"""
    match = _PATH_RE.match(path or "")
    if not match:
        return None
    key, index, field = match.group(1), match.group(2), match.group(3)

    if index is not None:
        if key not in LIST_FIELDS or field not in LIST_FIELDS[key]:
            return None
        items = cfg.get(key)
        if not isinstance(items, list):
            return None
        pos = int(index)
        if pos < 0 or pos >= len(items) or not isinstance(items[pos], dict):
            return None
        value = items[pos].get(field)
    else:
        if key not in OBJECT_FIELDS or field not in OBJECT_FIELDS[key]:
            return None
        obj = cfg.get(key)
        if not isinstance(obj, dict):
            return None
        value = obj.get(field)

    return value if isinstance(value, str) else None


def _path_hint() -> str:
    lines = ["可用 path 规则（只能改已存在条目的文本字段，不得新增/删除条目）："]
    lines.append("- 对象型：" + ", ".join(f"{k}.<field>" for k in OBJECT_FIELDS))
    lines.append("- 列表型：<listKey>[<index>].<field>，索引从 0 开始且必须已存在")
    for key, fields in LIST_FIELDS.items():
        lines.append(f"  {key}: {', '.join(sorted(fields))}")
    lines.append("- 禁止改写：联系方式、work_time / edu_time / skill_level、任何非文本字段")
    return "\n".join(lines)


def build_search_query(payload: Dict[str, Any]) -> str:
    bits = [
        payload.get("industry", ""),
        payload.get("city", ""),
        payload.get("window", ""),
        payload.get("goal", ""),
        _clip(payload.get("jd", ""), 80),
    ]
    base = " ".join(str(b).strip() for b in bits if str(b).strip())
    return f"{base} 招聘 岗位JD 能力要求 技术趋势".strip()


async def _ddg_search(query: str, client: httpx.AsyncClient) -> List[Dict[str, str]]:
    """DuckDuckGo HTML 检索（无需 key，best-effort 解析）"""
    resp = await client.get(
        "https://html.duckduckgo.com/html/",
        params={"q": query},
        headers={"User-Agent": "Mozilla/5.0 (compatible; resume-lab/1.0)"},
    )
    resp.raise_for_status()
    html = resp.text
    pattern = re.compile(
        r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        re.S,
    )
    sources: List[Dict[str, str]] = []
    for url, title in pattern.findall(html):
        clean = _TAG_RE.sub("", title).strip()
        if clean and url:
            sources.append({"title": _clip(clean, 160), "url": url, "snippet": ""})
        if len(sources) >= config.SEARCH_MAX_RESULTS:
            break
    return sources


async def _tavily_search(query: str, client: httpx.AsyncClient) -> List[Dict[str, str]]:
    resp = await client.post(
        "https://api.tavily.com/search",
        json={
            "api_key": config.TAVILY_API_KEY,
            "query": query,
            "max_results": config.SEARCH_MAX_RESULTS,
            "search_depth": "basic",
        },
    )
    resp.raise_for_status()
    return [
        {
            "title": _clip(item.get("title", "")),
            "url": _clip(item.get("url", "")),
            "snippet": _clip(item.get("content", ""), 300),
        }
        for item in resp.json().get("results", [])
    ]


async def search_industry(
    payload: Dict[str, Any],
) -> Tuple[List[Dict[str, str]], List[str]]:
    """返回 (检索来源, 警告)。任何失败都降级为模型通用知识，不阻塞主流程。"""
    provider = config.SEARCH_PROVIDER
    if provider == "auto":
        # 有 key 就自动开启实时检索，没 key 就自动关闭，切换时无需改两处配置
        provider = "tavily" if config.TAVILY_API_KEY else "none"
    if provider == "none":
        return [], ["未启用实时检索（SEARCH_PROVIDER=none/auto 且无检索密钥），本次基于模型通用知识"]
    if provider == "tavily" and not config.TAVILY_API_KEY:
        return [], ["已选择 tavily 检索但未配置 TAVILY_API_KEY，本次基于模型通用知识"]
    if provider not in ("tavily", "ddg"):
        return [], [f"未知检索方式 SEARCH_PROVIDER={provider}，本次基于模型通用知识"]

    query = build_search_query(payload)
    try:
        async with httpx.AsyncClient(
            timeout=config.SEARCH_TIMEOUT, follow_redirects=True
        ) as client:
            if provider == "tavily":
                sources = await _tavily_search(query, client)
            else:
                sources = await _ddg_search(query, client)
        if not sources:
            return [], ["实时检索未返回有效结果，本次基于模型通用知识"]
        return sources[: config.SEARCH_MAX_RESULTS], []
    except Exception as exc:  # noqa: BLE001
        return [], [f"实时检索失败（{provider}: {exc}），已降级为模型通用知识"]


def build_messages(
    payload: Dict[str, Any],
    sanitized: Dict[str, Any],
    sources: List[Dict[str, str]],
) -> List[Dict[str, str]]:
    lang_note = "使用简体中文" if payload.get("lang") == "zh_CN" else "Use English"
    sections = payload.get("sections") or ["polish", "glossary", "plan"]
    enabled = "、".join(
        name
        for key, name in (
            ("polish", "简历润色与问题诊断"),
            ("glossary", "术语规范"),
            ("plan", "个人定制学习计划 / 专项提升"),
        )
        if key in sections
    ) or "简历润色与问题诊断"

    system = f"""你是一位资深招聘顾问 + 技术简历教练。请{lang_note}输出，且【只输出一个 JSON 对象】。

本次需要完成：{enabled}。未要求的部分对应数组返回空数组 / 空对象。

【JSON 输出硬约束】必须严格遵守，否则系统无法解析：
- 输出必须是单个合法 JSON 对象，首字符为 {{，末字符为 }}，前后不要任何解释文字、注释或 Markdown 围栏。
- 字符串内禁止裸换行与制表符：需要换行一律写成 \\n；字符串内的双引号一律写成 \\"；禁止尾随逗号。
- 键名与字符串一律使用英文半角双引号；尽量紧凑输出，不要无谓缩进。
- 数量上限：industryNotes ≤ 3、issues ≤ 6、rewrites ≤ 8、glossary ≤ 8、gapMatrix ≤ 6、stages ≤ 3、resources ≤ 5。宁可少写，也绝不输出不完整的 JSON。

核心原则：
1. 严禁编造经历、项目、数据、学历、公司或时间；只做措辞润色、术语规范化、结构优化与 STAR/量化表达改写。
2. 改写必须忠于原文事实，保留原有换行与编号习惯，长度与原文相近，不堆砌 buzzword。
3. 结合给出的「实时行业检索」材料判断当前岗位要求与技术趋势；材料不足时基于通用行业认知，并明确说明不确定性。
4. 若提供了 JD，需做能力项对齐：指出匹配项、缺口项，并让学习计划优先补齐高优先级缺口。
5. 【严禁编造与占位符】改写文本里不得出现 XX%、X年、待补充、<公司名> 等占位符；原文没有提到的技术栈、年限、指标、项目一律不得写入 after。信息不足时只做措辞规范化与术语统一，不要套用 STAR / 量化模板硬凑内容。

{_path_hint()}

JSON 结构（字段必须齐全）：
{{
  "summary": "整体评价，120 字以内",
  "industryNotes": ["结合当前行业/岗位的判断，最多 5 条"],
  "issues": [{{"severity": "high|medium|low", "path": "字段 path 或空字符串", "message": "问题描述"}}],
  "rewrites": [{{"path": "字段 path", "after": "改写后的完整文本", "reason": "改写理由，40 字以内"}}],
  "glossary": [{{"from": "原文用语", "to": "建议术语", "reason": "原因"}}],
  "plan": {{
    "target": "目标岗位",
    "gapMatrix": [{{"skill": "能力项", "required": "JD 要求", "current": "简历现状", "gap": "high|medium|low"}}],
    "stages": [{{"period": "第 1-2 周", "focus": "阶段主题", "items": ["具体动作"], "deliverable": "可验收产出"}}],
    "resources": ["学习资源或实践建议"]
  }}
}}"""

    context = {
        "目标岗位 / 诉求": payload.get("goal", ""),
        "行业": payload.get("industry", ""),
        "城市": payload.get("city", ""),
        "时间窗": payload.get("window", ""),
        "招聘 JD": _clip(payload.get("jd", ""), 6000),
        "实时行业检索": sources or "（无可用实时材料）",
        "当前简历数据（已脱敏）": sanitized,
    }
    user = "请基于以下材料分析，并给出可逐条应用的改写建议：\n\n" + json.dumps(
        context, ensure_ascii=False, indent=2
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


async def call_llm(
    messages: List[Dict[str, str]],
    profile: Optional[ProviderProfile] = None,
    usage_out: Optional[Dict[str, Any]] = None,
) -> str:
    """按档位调用模型；usage_out 用于回传 token 用量供记账"""
    prof = profile or providers.get_profile("free")
    url = f"{prof.base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {prof.api_key}",
        "Content-Type": "application/json",
    }
    payload_messages = messages
    if prof.no_think:
        # Qwen3 支持在 prompt 中加 /no_think 关闭思考，避免 token 全耗在 reasoning 上
        payload_messages = [
            {
                **msg,
                "content": f"/no_think\n{msg.get('content', '')}"
                if msg.get("role") == "user"
                else msg.get("content", ""),
            }
            for msg in messages
        ]
    body: Dict[str, Any] = {
        "model": prof.model,
        "messages": payload_messages,
        "temperature": config.AI_TEMPERATURE,
    }
    json_mode = prof.json_mode
    if json_mode:
        # 端点侧强制合法 JSON，比事后修补更可靠
        body["response_format"] = {"type": "json_object"}
    # 本地 Ollama 绕过环境代理直连；远程服务（如 DeepSeek）沿用环境代理
    async with httpx.AsyncClient(
        timeout=prof.timeout, trust_env=not _is_local(url)
    ) as client:
        resp = await client.post(url, json=body, headers=headers)
        if resp.status_code >= 400 and json_mode:
            detail = resp.text[:300].lower()
            unsupported = (
                "response_format",
                "json_object",
                "not supported",
                "unsupported",
            )
            if any(key in detail for key in unsupported):
                # 端点不支持结构化输出：去掉参数重试一次，保证兼容性
                body.pop("response_format", None)
                resp = await client.post(url, json=body, headers=headers)
        if resp.status_code >= 400:
            raise RuntimeError(f"LLM 返回 {resp.status_code}: {resp.text[:300]}")
        data = resp.json()
    if usage_out is not None and isinstance(data.get("usage"), dict):
        usage_out.update(data["usage"])
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("LLM 响应格式异常") from exc


def extract_json(text: str) -> Dict[str, Any]:
    """解析模型输出：容忍围栏、尾随逗号、字符串内裸换行 / 未转义引号与截断。

    供外部与测试直接调用；analyze 内部使用 loads_loose 以便走降级分支。
    """
    parsed, error = json_repair.loads_loose(text)
    if parsed is None:
        raise ValueError(f"模型返回的 JSON 无法解析（{error}）")
    return parsed


def normalize(
    raw: Dict[str, Any],
    cfg: Dict[str, Any],
    warnings: List[str],
    sections: List[str],
) -> Dict[str, Any]:
    """把模型输出收敛成前端可直接渲染 / 应用的结构"""
    result: Dict[str, Any] = {
        "summary": _clip(raw.get("summary"), 400),
        "sources": [],
        "industryNotes": [],
        "issues": [],
        "rewrites": [],
        "glossary": [],
        "plan": {},
        "warnings": list(warnings),
    }

    for note in (raw.get("industryNotes") or [])[:5]:
        if isinstance(note, str) and note.strip():
            result["industryNotes"].append(_clip(note))
    for item in (raw.get("issues") or [])[:12]:
        if isinstance(item, dict) and item.get("message"):
            result["issues"].append(
                {
                    "severity": _clip(item.get("severity"), 10) or "low",
                    "path": _clip(item.get("path"), 60),
                    "message": _clip(item.get("message")),
                }
            )
    glossary_items = (raw.get("glossary") or []) if "glossary" in sections else []
    for item in glossary_items[:15]:
        if isinstance(item, dict) and item.get("from") and item.get("to"):
            result["glossary"].append(
                {
                    "from": _clip(item.get("from"), 100),
                    "to": _clip(item.get("to"), 100),
                    "reason": _clip(item.get("reason"), 200),
                }
            )

    skipped_placeholder = 0
    if "polish" in sections:
        for item in (raw.get("rewrites") or [])[: MAX_REWRITES * 2]:
            if not isinstance(item, dict):
                continue
            path = _clip(item.get("path"), 60)
            before = get_value(cfg, path)
            after = _clip(item.get("after"), MAX_AFTER_LEN).strip()
            if before is None or not after or after == before:
                continue
            if _PLACEHOLDER_RE.search(after):
                skipped_placeholder += 1
                continue
            result["rewrites"].append(
                {
                    "id": f"r{len(result['rewrites']) + 1}",
                    "path": path,
                    "before": before,
                    "after": after,
                    "reason": _clip(item.get("reason"), 120),
                }
            )
            if len(result["rewrites"]) >= MAX_REWRITES:
                break

    if "plan" in sections and isinstance(raw.get("plan"), dict):
        plan = raw["plan"]
        result["plan"] = {
            "target": _clip(plan.get("target"), 100),
            "gapMatrix": [
                {
                    "skill": _clip(i.get("skill"), 80),
                    "required": _clip(i.get("required"), 200),
                    "current": _clip(i.get("current"), 200),
                    "gap": _clip(i.get("gap"), 10) or "medium",
                }
                for i in (plan.get("gapMatrix") or [])[:12]
                if isinstance(i, dict)
            ],
            "stages": [
                {
                    "period": _clip(s.get("period"), 60),
                    "focus": _clip(s.get("focus"), 120),
                    "items": [_clip(x, 200) for x in (s.get("items") or [])[:6]],
                    "deliverable": _clip(s.get("deliverable"), 200),
                }
                for s in (plan.get("stages") or [])[:6]
                if isinstance(s, dict)
            ],
            "resources": [
                _clip(r, 200) for r in (plan.get("resources") or [])[:8]
            ],
        }

    if skipped_placeholder:
        result["warnings"].append(
            f"已过滤 {skipped_placeholder} 条含占位符（如 XX%、X年）的改写建议，"
            "避免把未核实信息写入简历。"
        )

    return result


async def analyze(
    payload: Dict[str, Any],
    profile: Optional[ProviderProfile] = None,
    usage_out: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    cfg = payload.get("config") or {}
    sections = payload.get("sections") or ["polish", "glossary", "plan"]
    prof = profile or providers.get_profile("free")
    # 实时行业检索只有付费档开启（Tavily 按次计费）
    if prof.search:
        sources, warnings = await search_industry(payload)
    else:
        sources, warnings = [], []
    messages = build_messages(payload, sanitize_config(cfg), sources)
    content = await call_llm(messages, prof, usage_out)
    raw, parse_error = json_repair.loads_loose(content)

    if raw is None:
        # 解析失败不再直接 502：保留原始输出，结果仍会展示并自动存档
        print(
            "[ai] JSON 解析失败: %s\n[ai] 模型输出前 800 字: %r"
            % (parse_error, (content or "")[:800]),
            flush=True,
        )
        degraded_warning = (
            "模型返回内容不是合法 JSON，本次未生成可应用的改写建议；原始输出已保留在下方。"
            "建议重试、只勾选一项分析能力，或换用对 JSON 更稳定的模型。"
            "（诊断：%s）" % _clip(parse_error or "", 160)
        )
        result = normalize({}, cfg, warnings + [degraded_warning], sections)
        result["summary"] = "本次模型输出无法解析为结构化结果，原始内容已保留，可手动参考。"
        result["rawText"] = _clip(content, 6000)
    else:
        result = normalize(raw, cfg, warnings, sections)
        result["rawText"] = ""

    result["sources"] = sources
    return result
