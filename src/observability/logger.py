"""
结构化 trace 日志 —— 每行一个 JSON，写 logs/traces.jsonl。

设计依据 §6：出问题能回答「它第几轮走了哪条路、检索到没有、花多少 token、为什么判失败」。
没有 trace 的 agent 不可运维 —— 这是作品集里必须有的东西。
"""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime
from pathlib import Path

from ..config import TRACE_PATH


def new_trace_id() -> str:
    return uuid.uuid4().hex[:12]


def write_trace(
    trace_id: str,
    *,
    user_input: str,
    route: str,
    retrieved_count: int = 0,
    llm_calls: int = 0,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cost_estimate: float = 0.0,
    latency_ms: int = 0,
    validator_ok: bool | None = None,
    final_status: str = "ok",
    error: str | None = None,
) -> dict:
    """追加一条 trace。写失败不影响主流程（日志不能把服务搞挂）。"""
    record = {
        "trace_id": trace_id,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "user_input": user_input[:80],  # 摘要，不记全文
        "route": route,
        "retrieved": retrieved_count,
        "llm_calls": llm_calls,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_estimate": cost_estimate,
        "latency_ms": latency_ms,
        "validator_ok": validator_ok,
        "final_status": final_status,
        "error": error,
    }
    try:
        path = Path(TRACE_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass  # 日志失败绝不影响主流程
    return record
