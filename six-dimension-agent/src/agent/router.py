"""
意图路由 —— 纯代码规则，不调模型。

设计取舍（见设计文档 §4.1）：
- 判据顺序固定：answer > feedback > review > status > quiz > teach
- 短句意图（answer/feedback）优先，否则会被长规则吃掉
- 拿不准归 teach：宁可多讲，不要乱出题
"""
from __future__ import annotations

import re
from enum import Enum


class Intent(str, Enum):
    ANSWER = "answer"
    FEEDBACK = "feedback"
    REVIEW = "review"
    STATUS = "status"
    QUIZ = "quiz"
    TEACH = "teach"


# "A" / "选B" / "答案是C" / "我选d。" —— 整句必须是单个选项，避免误伤正文里的字母
_ANSWER_RE = re.compile(r"^\s*(?:选|我选|答案(?:是)?|选的是)?\s*([ABCDabcd])\s*[。.!！]?\s*$")

# 错因信号：全角罗马数字是强信号；半角只在明确搭配时算，避免 "I think..." 误判
_FEEDBACK_FULLWIDTH = re.compile(r"[ⅠⅡⅢ]")
_FEEDBACK_HALFWIDTH = re.compile(r"^(?:[Ii]|[Ii]{2,3})\s*(?:类|型|错|典型)?\s*[。.!！]?$", re.I)
_FEEDBACK_WORDS = ("蒙对", "蒙的", "蒙题", "空着", "空题", "典型错", "典型错误", "看错", "算错")

_REVIEW_WORDS = ("复习", "变式", "回顾", "再来一题", "再练")
_STATUS_WORDS = ("进度", "统计", "掌握", "面板", "学了多少", "错题本", "错题统计")
_QUIZ_WORDS = ("出题", "考我", "考考", "来一道", "来一题", "测我", "测试", "出道", "出个题")


def route(text: str) -> Intent:
    """把用户这句话映射到唯一意图。永远返回 Intent，不抛异常。"""
    s = (text or "").strip()

    # 1. 报答案：整句是单个选项字母
    if _ANSWER_RE.match(s):
        return Intent.ANSWER

    # 2. 错因反馈
    if (
        _FEEDBACK_FULLWIDTH.search(s)
        or _FEEDBACK_HALFWIDTH.match(s)
        or any(w in s for w in _FEEDBACK_WORDS)
    ):
        return Intent.FEEDBACK

    # 3. 复习
    if any(w in s for w in _REVIEW_WORDS):
        return Intent.REVIEW

    # 4. 进度
    if any(w in s for w in _STATUS_WORDS):
        return Intent.STATUS

    # 5. 出题
    if any(w in s for w in _QUIZ_WORDS):
        return Intent.QUIZ

    # 6. 兜底：教学
    return Intent.TEACH


def extract_answer(text: str) -> str | None:
    """从 answer 意图里抽出大写选项字母；非 answer 返回 None。"""
    s = (text or "").strip()
    m = _ANSWER_RE.match(s)
    return m.group(1).upper() if m else None
