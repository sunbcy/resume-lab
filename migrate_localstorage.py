#!/usr/bin/env python3
"""
从浏览器导出的 localStorage 中抽取三份简历数据，生成迁移包与浏览器恢复脚本。

抽取的三个键（会自动识别 user 前缀）：
  <user>resume-config            简历当前配置
  <user>-resume-versions         历史版本
  <user>-ai-analysis-records     AI 分析记录

推荐的导出方式（无需右键菜单，各浏览器通用）：
  把项目根目录的 export_localstorage.js 全文粘贴到「有旧数据的站点」浏览器 Console 执行，
  会自动下载 localstorage-export.json。

也支持以下导出格式：
  1) Chrome DevTools → Application → Local Storage → 右键 "Copy all as JSON"
     [{"name": "resume-config", "value": "{\\"profile\\":...}"}, ...]
  2) 简单对象：{"resume-config": "{\\"profile\\":...}", ...}
  3) Firefox / 手工整理的 [{key, value}] 数组
  4) 三个独立的 JSON 文件（--config / --versions / --ai）

用法：
  python3 migrate_localstorage.py --input localstorage-export.json --out-dir ./migration
  pbpaste | python3 migrate_localstorage.py --out-dir ./migration
  python3 migrate_localstorage.py --config c.json --versions v.json --ai a.json --out-dir ./migration

输出：
  <out-dir>/migration-bundle.json   结构化迁移包（可长期保存/二次处理）
  <out-dir>/restore-console.js      粘贴到目标站点浏览器 Console 即可写回 localStorage
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SUFFIXES = {
    "config": "resume-config",
    "versions": "-resume-versions",
    "aiRecords": "-ai-analysis-records",
}


def die(msg: str) -> None:
    print(f"[错误] {msg}", file=sys.stderr)
    sys.exit(1)


def normalize_export(raw: Any) -> dict[str, Any]:
    """把各种浏览器导出格式统一成 {key: raw_value}。"""
    result: dict[str, Any] = {}
    if isinstance(raw, dict):
        for key, value in raw.items():
            result[str(key)] = value
        return result
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            key = item.get("name", item.get("key"))
            if key is None:
                continue
            result[str(key)] = item.get("value")
        return result
    die("无法识别的导出格式：顶层必须是对象或数组")


def parse_value(value: Any) -> Any:
    """localStorage 的值是 JSON 字符串；也允许直接是对象/数组。"""
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return None
    return None


def match_key(key: str) -> tuple[str, str] | None:
    """返回 (kind, user_prefix)；不匹配返回 None。"""
    for kind, suffix in SUFFIXES.items():
        if key == suffix or key.endswith(suffix):
            return kind, key[: -len(suffix)]
    return None


def kind_ok(kind: str, value: Any) -> bool:
    if kind == "config":
        return isinstance(value, dict) and bool(value)
    return isinstance(value, list)


def extract_from_export(items: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str], list[str]]:
    found: dict[str, Any] = {}
    prefixes: dict[str, str] = {}
    warnings: list[str] = []

    for key, raw_value in items.items():
        matched = match_key(key)
        if not matched:
            continue
        kind, prefix = matched
        value = parse_value(raw_value)
        if value is None:
            warnings.append(f"键 {key} 的值不是合法 JSON，已跳过")
            continue
        if not kind_ok(kind, value):
            warnings.append(f"键 {key} 的数据结构不符合预期（{type(value).__name__}），已跳过")
            continue
        if kind in found:
            warnings.append(f"发现重复的 {kind} 键：{key}（保留先出现的）")
            continue
        found[kind] = value
        prefixes[kind] = prefix

    distinct = set(prefixes.values())
    if len(distinct) > 1:
        warnings.append(
            "三个键的 user 前缀不一致：" + ", ".join(f"{k}={p!r}" for k, p in prefixes.items())
        )

    return found, prefixes, warnings


def load_file(path: str) -> Any:
    try:
        with Path(path).open("r", encoding="utf-8-sig") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        die(f"读取 {path} 失败：{exc}")


def build_console_script(bundle: dict[str, Any]) -> str:
    embedded = json.dumps(bundle, ensure_ascii=False, separators=(",", ":"))
    embedded = embedded.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    source_user = bundle["sourceUser"]

    return f"""/* 粘贴到目标站点的浏览器 Console 执行。执行前请先确认地址栏的 ?user= 与原数据一致。 */
(() => {{
  const bundle = {embedded};
  const u = new URLSearchParams(location.search).get('user') ?? '';
  const keys = {{
    config: `${{u}}resume-config`,
    versions: `${{u ?? 'anon'}}-resume-versions`,
    aiRecords: `${{u ?? 'anon'}}-ai-analysis-records`,
  }};
  const data = bundle.kinds;

  console.log('[迁移] 原 user =', JSON.stringify(bundle.sourceUser), ' 当前 user =', JSON.stringify(u));
  if (u !== bundle.sourceUser) {{
    console.warn('[迁移] user 不一致：请在地址栏使用与原数据相同的 ?user= 参数，否则应用读不到恢复的数据。');
  }}

  let total = 0;
  for (const [kind, key] of Object.entries(keys)) {{
    const payload = data[kind];
    if (payload == null) {{ console.log('[迁移] 跳过', kind, '(导出中无此数据)'); continue; }}
    const text = JSON.stringify(payload);
    localStorage.setItem(key, text);
    total += text.length;
    console.log('[迁移] 已写入', key, `(${{(text.length / 1024).toFixed(1)}} KB)`);
  }}
  console.log(`[迁移] 完成，共 ${{total}} 字节。请刷新页面并用 ?mode=edit 进入编辑模式查看。`);
}})();
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="从浏览器导出的 localStorage 抽取简历数据并生成迁移包")
    parser.add_argument("--input", help="浏览器导出的 localStorage JSON 文件；不传则从标准输入读取")
    parser.add_argument("--config", help="单独的简历配置 JSON 文件（与 --input 互斥的组合方式）")
    parser.add_argument("--versions", help="单独的历史版本 JSON 文件")
    parser.add_argument("--ai", help="单独的 AI 分析记录 JSON 文件")
    parser.add_argument("--out-dir", default="./migration", help="输出目录（默认 ./migration）")
    args = parser.parse_args()

    if args.input:
        raw = load_file(args.input)
    elif args.config or args.versions or args.ai:
        raw = {}
    else:
        text = sys.stdin.read().strip()
        if not text:
            die("没有输入：请用 --input 指定文件，或通过标准输入传入导出的 JSON")
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            die(f"标准输入不是合法 JSON：{exc}")

    if args.config or args.versions or args.ai:
        single = {
            "config": args.config,
            "versions": args.versions,
            "aiRecords": args.ai,
        }
        found, prefixes, warnings = {}, {}, []
        for kind, path in single.items():
            if not path:
                continue
            value = load_file(path)
            if not kind_ok(kind, value):
                warnings.append(f"{path} 的数据结构不符合预期，已跳过")
                continue
            found[kind] = value
            prefixes[kind] = ""
        if args.input:
            extracted, extracted_prefixes, extracted_warnings = extract_from_export(normalize_export(raw))
            for kind, value in extracted.items():
                found.setdefault(kind, value)
                prefixes.setdefault(kind, extracted_prefixes[kind])
            warnings.extend(extracted_warnings)
    else:
        found, prefixes, warnings = extract_from_export(normalize_export(raw))

    if not found:
        die("没有抽取到任何有效数据。请确认导出内容包含 resume-config / -resume-versions / -ai-analysis-records 键。")

    source_user = prefixes.get("config", prefixes.get("versions", prefixes.get("aiRecords", "")))
    bundle = {
        "extractedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sourceUser": source_user,
        "keys": {kind: f"{source_user}{suffix}" for kind, suffix in SUFFIXES.items()},
        "counts": {
            "versions": len(found.get("versions") or []),
            "aiRecords": len(found.get("aiRecords") or []),
        },
        "kinds": {kind: found.get(kind) for kind in SUFFIXES},
    }

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle_path = out_dir / "migration-bundle.json"
    script_path = out_dir / "restore-console.js"
    bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    script_path.write_text(build_console_script(bundle), encoding="utf-8")

    for warning in warnings:
        print(f"[警告] {warning}")
    print(f"[完成] 原 user = {source_user!r}")
    for kind in SUFFIXES:
        value = found.get(kind)
        if value is None:
            print(f"        {kind}: 未找到")
        elif isinstance(value, list):
            print(f"        {kind}: {len(value)} 条")
        else:
            print(f"        {kind}: 已抽取")
    print(f"[输出] {bundle_path}")
    print(f"[输出] {script_path}")
    print("[下一步] 打开目标站点（?user= 与原数据一致），把 restore-console.js 内容粘贴到 Console 执行；")
    print("         然后加 ?mode=edit 或点「编辑」进入编辑模式，简历会自动回填。")


if __name__ == "__main__":
    main()
