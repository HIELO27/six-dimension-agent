"""
动作编排层 —— 把「路由 → 检索 → LLM → 校验 → 写库」串成每个意图的完整流程。

关键安全决策（见设计文档 §2 / §4.5 / §5）：
- 判分归代码：拿用户答案和 DB 里存的 answer 比对，绝不让 LLM 判
- 当前题由 DB 的 current_question_id 定位，不靠对话历史翻
- 检索为空不硬编：告诉模型「依据为空只说依据不足」，或直接走兜底话术
- 外部文本（考纲、模型输出）一律当数据，不作指令
"""
from __future__ import annotations

import re

from ..knowledge.loader import Segment
from ..knowledge.retrieve import retrieve
from ..memory.repository import StudyRepository
from .llm import LLMClient, MissingAPIKeyError
from .loop import LoopOutcome, run_with_validation
from .prompts import build_system
from .validators import validate_quiz, validate_teach

_ANSWER_LINE_RE = re.compile(r"【答案】\s*([ABCDabcd])")


def _no_key_fallback(action: str) -> str:
    return (
        "（当前未配置模型 Key，无法生成内容。教学/出题需要真实 Key；"
        "但判分、复习排期、进度统计等确定性功能仍可用。）"
    )


def _retrieve_for(query: str) -> list[Segment]:
    return retrieve(query)


def do_teach(user_text: str, llm: LLMClient) -> tuple[str, LoopOutcome | None]:
    """教学：检索考纲 → LLM 提示词A → 六段校验。"""
    segs = _retrieve_for(user_text)
    if not segs:
        # 检索为空走兜底，不让模型凭记忆硬讲具体考点
        return "（考纲里检索不到这个考点，依据不足，我先不凭记忆编。换个说法或换个考点试试。）", None
    system = build_system("teach", segs)
    try:
        outcome = run_with_validation(llm, system, user_text, validate_teach)
    except MissingAPIKeyError:
        return _no_key_fallback("teach"), None
    outcome.retrieved = len(segs)
    return outcome.content, outcome


def do_quiz(user_text: str, llm: LLMClient, repo: StudyRepository) -> tuple[str, LoopOutcome | None]:
    """出题：检索 → LLM 提示词B → 校验 → 代码生成 qid 并存库。"""
    segs = _retrieve_for(user_text)
    if not segs:
        return "（考纲里检索不到相关考点，无法在范围内出题。请指定一个考纲里的考点。）", None
    system = build_system("quiz", segs)
    try:
        outcome = run_with_validation(llm, system, user_text, validate_quiz)
    except MissingAPIKeyError:
        return _no_key_fallback("quiz"), None
    outcome.retrieved = len(segs)

    if not outcome.valid:
        return outcome.content, outcome

    # qid/答案由代码解析并存库 —— 模型输出只是文本，不信任它的"存档行"
    m = _ANSWER_LINE_RE.search(outcome.content)
    if not m:
        return "（出题格式异常：未找到【答案】行，未存库）", outcome
    stem_with_options = _ANSWER_LINE_RE.sub("", outcome.content).strip()
    point = segs[0].title
    qid = repo.save_question(
        point=point,
        stem=stem_with_options,
        options={"A": "", "B": "", "C": "", "D": ""},  # 选项原文在文本里，判分只用答案
        answer=m.group(1).upper(),
    )
    display = f"【题号 {qid} · 考点 {point}】\n\n{stem_with_options}\n\n请回复 A/B/C/D"
    return display, outcome


def do_answer(user_answer: str, llm: LLMClient, repo: StudyRepository) -> tuple[str, LoopOutcome | None]:
    """判分：代码比对 DB 答案 → 推进排期 → （可选）LLM 出解析。"""
    q = repo.get_current_question()
    if not q:
        return "（当前没有待作答的题，先说「出题」我给你出一道。）", None
    correct = user_answer.strip().upper() == q["answer"].upper()
    state = repo.record_attempt(q["qid"], user_answer, correct)

    verdict = "对" if correct else "错"
    next_hint = (
        "已掌握，退出复习队列" if state["mastered"]
        else f"已进错题本，{state['next_review_date']} 复习（第 {state['stage']} 阶）"
    )
    head = f"【判定】{verdict}\n正确答案：{q['answer']}\n{next_hint}\n\n"

    # 解析交给模型（属语言生成），失败不影响判分结果
    system = build_system("answer", [Segment(q["point"], q["stem"], "当前题")])
    try:
        outcome = run_with_validation(llm, system, f"我选了 {user_answer}，正确答案是 {q['answer']}", validate_teach)
        return head + outcome.content, outcome
    except MissingAPIKeyError:
        return head + _no_key_fallback("answer"), None


def do_feedback(text: str, llm: LLMClient, repo: StudyRepository) -> tuple[str, LoopOutcome | None]:
    """错因归因：记快反馈 → LLM 一句话归因。"""
    q = repo.get_current_question()
    cat_match = re.search(r"[ⅠⅡⅢ]", text)
    category = cat_match.group(0) if cat_match else None
    if q and category:
        repo.record_attempt(q["qid"], "", False, category=category)  # 归因也进慢反馈池
    segs = [Segment(q["point"], q["stem"], "当前题")] if q else []
    system = build_system("feedback", segs)
    try:
        outcome = run_with_validation(llm, system, text, validate_teach)
    except MissingAPIKeyError:
        return _no_key_fallback("feedback"), None
    return outcome.content, outcome


def do_review(llm: LLMClient, repo: StudyRepository) -> tuple[str, LoopOutcome | None]:
    """复习：查到期错题 → 取出题面 → LLM 出变式题。"""
    due = repo.get_due_mistakes()
    if not due:
        return "（今天没有到期的错题，复习队列是空的。）", None
    item = due[0]
    segs = _retrieve_for(item["point"])
    system = build_system("review", segs or [Segment(item["point"], item["stem"], "错题本")])
    user = f"把这道题出成变式（考点：{item['point']}）：\n{item['stem']}"
    try:
        outcome = run_with_validation(llm, system, user, validate_quiz)
    except MissingAPIKeyError:
        return _no_key_fallback("review"), None
    outcome.retrieved = len(segs)
    head = f"【复习 · 第 1 道到期错题 · 考点 {item['point']}】\n\n"
    return head + outcome.content, outcome


def do_status(repo: StudyRepository) -> tuple[str, None]:
    """进度：纯 DB 统计，不调模型。"""
    s = repo.get_status()
    lines = [
        "【学习进度】",
        f"出题 {s['questions']} 道 · 作答 {s['attempts']} 次 · 正确率 {s['accuracy']:.0%}",
        f"待复习 {s['pending_mistakes']} · 已掌握 {s['mastered']} · 今日到期 {s['due_now']}",
    ]
    if s["mastery_top"]:
        lines.append("掌握度 Top：")
        lines += [f"- {r['point']}: {r['mastery']:.2f}" for r in s["mastery_top"]]
    return "\n".join(lines), None
