"""Token 成本计价（P1）：按模型单价把 usage 折算成美元。

单价单位：美元 / 1M tokens。默认表按 DeepSeek 公开价格量级估算，
可用 .env 的 PRICING_JSON 覆盖（模型名 -> {"input": x, "output": y}）。
本地模型单价为 0（无 API 支出）。未知模型计 0 并标记 known=false，避免虚报成本。
"""

import json
from typing import Any, Dict

from . import config

# 美元 / 1M tokens；deepseek-v4-pro 为占位价，按实际账单调整
DEFAULT_PRICES: Dict[str, Dict[str, float]] = {
    "deepseek-flash": {"input": 0.27, "output": 1.10},
    "deepseek-chat": {"input": 0.27, "output": 1.10},
    "deepseek-reasoner": {"input": 0.60, "output": 2.40},
    "deepseek-v4-pro": {"input": 2.00, "output": 8.00},
    # 本地 Ollama：无 API 成本
    "qwen3.8:27b-ctx64k": {"input": 0.0, "output": 0.0},
    "qwen3.8:27b-mlx": {"input": 0.0, "output": 0.0},
    "qwen2.5:14b-instruct-q4_K_M": {"input": 0.0, "output": 0.0},
}


def price_table() -> Dict[str, Dict[str, float]]:
    table = {k: dict(v) for k, v in DEFAULT_PRICES.items()}
    raw = (config.PRICING_JSON or "").strip()
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                for name, price in parsed.items():
                    if isinstance(price, dict):
                        table[str(name)] = {
                            "input": float(price.get("input", 0) or 0),
                            "output": float(price.get("output", 0) or 0),
                        }
        except Exception as exc:  # noqa: BLE001
            print(f"[pricing] PRICING_JSON 解析失败，使用默认价格表: {exc}", flush=True)
    return table


def _match(model: str, table: Dict[str, Dict[str, float]]) -> str:
    name = (model or "").strip()
    if name in table:
        return name
    # 兼容带日期后缀的模型名，如 deepseek-chat-2025xxxx
    for key in table:
        if name.startswith(key):
            return key
    return ""


def calculate(model: str, usage: Dict[str, Any]) -> Dict[str, Any]:
    """返回成本明细：input/output tokens、单价、成本（美元）与是否命中价格表"""
    table = price_table()
    key = _match(model, table)
    known = bool(key)
    price = table.get(key, {"input": 0.0, "output": 0.0})
    input_tokens = int((usage or {}).get("prompt_tokens") or 0)
    output_tokens = int((usage or {}).get("completion_tokens") or 0)
    input_cost = input_tokens * price["input"] / 1_000_000
    output_cost = output_tokens * price["output"] / 1_000_000
    return {
        "model": model,
        "pricedAs": key,
        "known": known,
        "inputTokens": input_tokens,
        "outputTokens": output_tokens,
        "inputPricePerM": price["input"],
        "outputPricePerM": price["output"],
        "inputCostUsd": round(input_cost, 6),
        "outputCostUsd": round(output_cost, 6),
        "costUsd": round(input_cost + output_cost, 6),
    }
