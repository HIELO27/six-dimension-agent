"""
Agent 主循环 —— 带三重熔断：最大轮数 / 总超时 / token 预算。

设计取舍：本 Agent 的每一步大多是「一次模型调用」就能完成（出一道题、讲一个点），
不需要 ReAct 那种「模型自己选工具、多轮探索」的循环。唯一的循环场景是
「输出校验失败 → 把错误回灌让模型改 → 重试」。所以循环次数天然很小，
熔断是防线（防模型死犟、防成本失控），不是常规路径。

注意：与主循环同级的危险操作闸门见 actions.py —— 判分/写库是确定性的，
真正不可逆的外部写操作（发消息、付款）若将来接入，必须在代码层加确认闸门，
不能只靠提示词。
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .. import config
from .llm import LLMClient, LLMResult
from .validators import ValidationResult


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class Budget:
    """熔断计数器：每次模型调用后累计 token 与墙钟时间。"""
    max_tokens: int = config.MAX_TOKENS_BUDGET
    timeout_sec: int = config.TIMEOUT_SEC
    used_tokens: int = 0
    started: float = field(default_factory=time.time)
    calls: int = 0

    def charge(self, result: LLMResult) -> None:
        self.calls += 1
        self.used_tokens += result.total_tokens
        if self.used_tokens > self.max_tokens:
            raise BudgetExceeded(
                f"token 预算超限：{self.used_tokens}/{self.max_tokens}"
            )
        if time.time() - self.started > self.timeout_sec:
            raise BudgetExceeded(f"墙钟超时：>{self.timeout_sec}s")


@dataclass
class LoopOutcome:
    content: str
    trace: list[dict]          # 每轮记录，唯一排障依据
    last_result: LLMResult | None
    valid: bool
    exhausted: bool = False    # 是否熔断/用尽重试仍未收敛
    retrieved: int = 0         # 检索命中数，写入 trace 供排障


def run_with_validation(
    llm: LLMClient,
    system: str,
    user: str,
    validator,
    max_turns: int = config.MAX_TURNS,
) -> LoopOutcome:
    """
    生成 + 校验循环：模型输出 → 代码校验 → 失败回灌重试，最多 max_turns 轮。

    返回 trace（必须）——没有 trace 的 agent 不可运维。
    预算用 total_tokens 累计，不是只看单次：第 N 轮输入会带上前几轮上下文。
    """
    budget = Budget()
    trace: list[dict] = []
    messages_user = [user]  # 重试时把校验错误追加进来
    last: LLMResult | None = None
    last_check: ValidationResult | None = None

    for turn in range(max_turns):
        # 熔断 1：轮数用尽（循环体末尾还有兜底，这里是硬上限）
        if turn >= max_turns:
            break

        try:
            last = llm.ask(system, "\n\n".join(messages_user))
        except BudgetExceeded as exc:
            trace.append({"turn": turn, "error": str(exc), "budget_exceeded": True})
            return LoopOutcome(
                content="（成本/时间已达上限，停止生成，请缩小问题范围）",
                trace=trace, last_result=last, valid=False, exhausted=True,
            )

        budget.charge(last)
        last_check = validator(last.content)
        trace.append({
            "turn": turn,
            "content_head": last.content[:80],
            "tokens": last.total_tokens,
            "latency_ms": last.latency_ms,
            "valid": last_check.ok,
            "errors": last_check.errors,
        })

        if last_check.ok:
            return LoopOutcome(
                content=last.content, trace=trace, last_result=last, valid=True
            )

        # 校验失败：把错误回灌，让模型改（最多重试到 max_turns）
        messages_user.append(
            "上一轮输出未通过校验，请严格按契约重出，只输出修正后的内容：\n"
            + "\n".join(f"- {e}" for e in last_check.errors)
        )

    # 熔断兜底：轮数用尽仍不合格，明确标记，不静默返回坏内容
    content = (
        "（已重试多轮仍不符合格式要求，停止生成，请联系人工或简化问题）"
    )
    return LoopOutcome(
        content=content, trace=trace, last_result=last,
        valid=False, exhausted=True,
    )
