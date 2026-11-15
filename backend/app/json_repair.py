"""轻量 JSON 修复：应对本地大模型输出的非严格 JSON。

不引入第三方依赖，按阶段尝试解析，返回首个成功的结果：
1. 剥离 Markdown 围栏与前后解释文字，按括号配平截取最外层对象；
2. 原样 json.loads；
3. 移除尾随逗号；
4. 状态机修复字符串内的裸换行 / 控制字符 / 未转义双引号；
5. 输出被截断时补齐未闭合的 ] 与 }。

设计目标：即使模型的 JSON 有瑕疵也尽量救回结构化结果；实在救不回时
返回明确错误，由上层降级保留原始输出，而不是直接抛 502。
"""

import json
import re
from typing import Any, Dict, Optional, Tuple

_FENCE_HEAD = re.compile(r"^\s*```(?:json|JSON)?\s*")
_FENCE_TAIL = re.compile(r"\s*```\s*$")
_TRAILING_COMMA = re.compile(r",(\s*[}\]])")
_DANGLING_KEY = re.compile(r',\s*"[^"]*"\s*:\s*$')

_CONTROL_ESCAPES = {
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
    "\b": "\\b",
    "\f": "\\f",
}


def _strip_fences(text: str) -> str:
    s = (text or "").strip()
    s = _FENCE_HEAD.sub("", s)
    s = _FENCE_TAIL.sub("", s)
    return s.strip()


def _outer_object(s: str) -> str:
    """从第一个 { 起做括号配平（跳过字符串），截取到匹配的 }"""
    start = s.find("{")
    if start < 0:
        return ""
    depth = 0
    in_string = False
    escaped = False
    for i in range(start, len(s)):
        ch = s[i]
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_string:
            escaped = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return s[start : i + 1]
    # 未闭合：返回剩余全文，交给截断补全处理
    return s[start:]


def _fix_strings(s: str) -> str:
    """状态机：转义字符串内的裸控制字符，并把疑似内容引号转义。

    关键判断：字符串内的一个 " 若其后（跳过空白）紧跟 : , } ] 或到结尾，
    视为字符串结束引号；否则视为内容里的裸引号，转成 \\"。
    """
    out = []
    in_string = False
    escaped = False
    n = len(s)
    for i, ch in enumerate(s):
        if escaped:
            # 已转义位置若又出现裸控制字符（如 "\\" 后跟真实换行），同样转义
            out.append(_CONTROL_ESCAPES.get(ch, ch))
            escaped = False
            continue
        if ch == "\\":
            if in_string:
                escaped = True
            out.append(ch)
            continue
        if ch == '"':
            if not in_string:
                in_string = True
                out.append(ch)
                continue
            j = i + 1
            while j < n and s[j] in " \t\r\n":
                j += 1
            nxt = s[j] if j < n else ""
            if nxt in (":", ",", "}", "]", ""):
                in_string = False
                out.append(ch)
            else:
                out.append('\\"')
            continue
        if in_string:
            if ch in _CONTROL_ESCAPES:
                out.append(_CONTROL_ESCAPES[ch])
            elif ord(ch) < 0x20:
                out.append("\\u%04x" % ord(ch))
            else:
                out.append(ch)
            continue
        out.append(ch)
    return "".join(out)


def _balance_closers(s: str) -> str:
    """补齐未闭合的 ] / }，并处理截断处残留的半截 key"""
    stack = []
    in_string = False
    escaped = False
    for ch in s:
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_string:
            escaped = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch in "{[":
            stack.append(ch)
        elif ch in "}]" and stack:
            stack.pop()
    if in_string:
        s += '"'
    s = _DANGLING_KEY.sub("", s)
    for opener in reversed(stack):
        s += "}" if opener == "{" else "]"
    return s


def loads_loose(text: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """返回 (解析后的对象, 错误说明)。成功时错误说明为 None。"""
    stripped = _strip_fences(text)
    balanced = _outer_object(stripped)
    if not balanced:
        return None, "模型输出中未找到 JSON 对象"

    # 括号配平可能被字符串内的裸引号干扰，再准备一个 rfind 兜底截取
    start = stripped.find("{")
    end = stripped.rfind("}")
    fallback = stripped[start : end + 1] if start >= 0 and end > start else ""

    def repair(variant: str) -> str:
        fixed = _fix_strings(variant)
        fixed = _TRAILING_COMMA.sub(r"\1", fixed)
        return fixed

    candidates = []
    for label, source in (("配平截取", balanced), ("末尾截取", fallback)):
        if not source:
            continue
        candidates.extend(
            [
                (f"{label}/原样", source),
                (f"{label}/尾随逗号", _TRAILING_COMMA.sub(r"\1", source)),
                (f"{label}/字符串修复", repair(source)),
                (f"{label}/截断补全", _balance_closers(repair(source))),
            ]
        )

    last_error = ""
    for label, candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = f"{label}: {exc}"
            continue
        if isinstance(parsed, dict):
            return parsed, None
        last_error = f"{label}: 顶层不是 JSON 对象"
    return None, last_error or "无法解析模型输出"
