"""
间隔复习排期 —— 纯函数，无 DB、无 IO，可单测。

对应设计文档 §4.7：1/3/7/15/30 天。
答对：stage 前进一格（到 5 视为已掌握）；答错：stage 回到 1。
"""
from __future__ import annotations

from datetime import date, timedelta

from ..config import REVIEW_STAGES

MAX_STAGE = len(REVIEW_STAGES)  # 5


def next_stage(current: int, correct: bool) -> int:
    """推进 stage。current 从 1 开始。"""
    cur = max(1, min(int(current), MAX_STAGE))
    if correct:
        return min(cur + 1, MAX_STAGE)
    return 1


def is_mastered(stage: int) -> bool:
    return stage >= MAX_STAGE


def next_review_date(current: int, correct: bool, today: date | None = None) -> date:
    """算出下一次复习日期。stage 推进后再查表。"""
    base = today or date.today()
    stage = next_stage(current, correct)
    return base + timedelta(days=REVIEW_STAGES[stage - 1])


def advance(current: int, correct: bool, today: date | None = None) -> dict:
    """一次作答后的完整结果，供仓储层直接写库。"""
    stage = next_stage(current, correct)
    base = today or date.today()
    return {
        "stage": stage,
        "next_review_date": base + timedelta(days=REVIEW_STAGES[stage - 1]),
        "mastered": is_mastered(stage),
    }
