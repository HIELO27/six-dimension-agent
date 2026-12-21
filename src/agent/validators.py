"""
输出校验 —— 模型输出出来后，代码逐条检查；不合格重试（最多 2 次），
仍不合格返回兜底话术并记 badcase。

这是防 BC-01（编考情/纠结外泄）和 BC-02（合同变换符号写反）的代码级护栏，
比只写提示词可靠——闸门在代码层，不在提示词层。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)


# ---- 通用硬伤：命中即失败（BC-01）----
_FABRICATION_PATTERNS = (
    "往年考过",
    "考试里没有这种写法",
    "我在纠结",
    "我纠结",
    "我拿不准",
    "真题里",
    "据我所知考过",
)
# BC-02：合同变换左右写反（正确写法应为 CᵀAC）
_BAD_CONTRACT_PATTERN = re.compile(r"P\s*\^\s*\{\\mathsf\s*T\}\s*A\s*P|P\s*\^\s*T\s*A\s*P")

# ---- 教学六段：每段给一组别名，命中任一个即算该段存在 ----
_TEACH_SECTIONS = (
    ("识别信号", ("识别信号", "识别", "信号")),
    ("解题路径", ("解题路径", "路径", "思路")),
    ("答案落点", ("答案落点", "落点", "答案")),
    ("干扰项归因", ("干扰项归因", "干扰项", "归因")),
    ("变式钩子", ("变式钩子", "变式")),
    ("秒杀结论", ("秒杀结论", "秒杀", "结论")),
)

_ANSWER_LINE_RE = re.compile(r"【答案】\s*([ABCDabcd])\s*")
_OPTION_RE = re.compile(r"^\s*[ABCDabcd]\s*[\.、．:：]", re.M)


def _common_checks(text: str) -> list[str]:
    errors: list[str] = []
    if not text or not text.strip():
        return ["输出为空"]
    # LaTeX 分隔符必须成对（$$...$$ 含 4 个 $，同样为偶数）
    if text.count("$") % 2 != 0:
        errors.append("LaTeX 分隔符不成对")
    for phrase in _FABRICATION_PATTERNS:
        if phrase in text:
            errors.append(f"疑似编考情/自我纠结外泄：{phrase}")
    if _BAD_CONTRACT_PATTERN.search(text):
        errors.append("合同变换符号左右写反（应为 CᵀAC）")
    return errors


def validate_teach(text: str) -> ValidationResult:
    """教学输出校验：六段齐全 + 通用硬伤。"""
    errors = _common_checks(text)
    for name, aliases in _TEACH_SECTIONS:
        if not any(a in text for a in aliases):
            errors.append(f"缺少段落：{name}")
    return ValidationResult(ok=not errors, errors=errors)


def validate_quiz(text: str) -> ValidationResult:
    """出题输出校验：题干 + ABCD 四选项 + 单独的【答案】X 行。"""
    errors = _common_checks(text)
    options = {m.group(0)[0].upper() for m in _OPTION_RE.finditer(text)}
    if len(options) < 4:
        errors.append(f"ABCD 选项不全（识别到 {sorted(options)}）")
    m = _ANSWER_LINE_RE.search(text)
    if not m:
        errors.append("缺少【答案】X 行")
    elif m.group(1).upper() not in "ABCD":
        errors.append(f"答案非法：{m.group(1)}")
    return ValidationResult(ok=not errors, errors=errors)
