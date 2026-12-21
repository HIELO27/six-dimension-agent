"""
关键词检索 —— 字符级 bigram 加权匹配，不引入向量库。

设计依据（§4.2）：两个考纲几百行，关键词足够，向量库是杀鸡用牛刀。
标题命中权重高于正文；检索为空时上层走兜底话术，绝不硬编考点。
"""
from __future__ import annotations

import re

from .loader import Segment, load_segments

TITLE_WEIGHT = 3
DEFAULT_TOP_K = 4
MIN_SCORE = TITLE_WEIGHT  # 低于此分视为「检索不到」，走兜底话术

# 查询里的元词/虚词不构成考点：含这些字的 bigram 一律丢弃。
# 否则「的考」「考点」「zzzz」这种通用串会命中几乎所有段落，击穿防幻觉闸门。
STOP_CHARS = set("的了是在和与及等这那我你他什么怎么一下讲讲来道考点考试题目讲说请问帮")
_CJK = re.compile(r"^[\u4e00-\u9fff]+$")


def _ngrams(text: str, n: int = 2) -> list[str]:
    s = re.sub(r"\s+", "", text or "")
    grams: list[str] = []
    for i in range(len(s) - n + 1):
        g = s[i : i + n]
        if not _CJK.match(g):          # 纯 ASCII/符号 bigram 无检索意义
            continue
        if any(c in STOP_CHARS for c in g):  # 虚词/元词 bigram 丢弃
            continue
        grams.append(g)
    return grams


def retrieve(query: str, segments: list[Segment] | None = None, top_k: int = DEFAULT_TOP_K) -> list[Segment]:
    """返回与 query 最相关的 top_k 个片段；无命中返回空列表。"""
    segs = segments if segments is not None else load_segments()
    grams = _ngrams(query)
    if not grams:
        return []

    scored: list[tuple[int, int, Segment]] = []
    for idx, seg in enumerate(segs):
        title_hits = sum(1 for g in grams if g in seg.title)
        body_hits = sum(1 for g in grams if g in seg.content)
        score = title_hits * TITLE_WEIGHT + body_hits
        if score >= MIN_SCORE:
            scored.append((score, -idx, seg))  # -idx 让同分时保持原文顺序

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [seg for _, _, seg in scored[:top_k]]
