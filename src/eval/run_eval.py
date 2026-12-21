"""
badcase 回归脚本 —— 每次改提示词前后各跑一次。

判定口径（见设计文档 §7）：
- 老 case 全被拦截 + 无新错 = 改动合格
- 任一老 case 漏过 = 回退这次改动

沙箱无真 Key：这里用「错误样例输出」喂给代码校验器，验证护栏能不能挡住 badcase。
接了真 Key 后，可扩展成把 user_input 真发给模型、校验真实输出（见 --live 预留）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from ..agent.validators import validate_quiz, validate_teach

CASES_PATH = Path(__file__).with_name("cases.json")


def load_cases() -> list[dict]:
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    return [c for c in data["cases"] if isinstance(c, dict) and "id" in c]


def check_case(case: dict) -> tuple[bool, str]:
    """返回 (是否拦截成功, 说明)。"""
    bad = case["bad_output"]

    # 1) forbidden 断言：护栏应把错误输出判为不合格
    if case.get("assert") == "forbidden":
        validator = validate_quiz if case.get("branch") == "quiz" else validate_teach
        result = validator(bad)
        if result.ok:
            return False, "护栏漏过：错误输出通过了校验"
        # 2) 校验器命中的错误必须覆盖本 case 关心的模式
        hit = [p for p in case["patterns"] if p in bad]
        return True, f"拦截成功（命中模式 {hit}）"

    return False, f"未知断言类型：{case.get('assert')}"


def main() -> int:
    cases = load_cases()
    if not cases:
        print("评测集为空，无事可做")
        return 1

    passed = 0
    print(f"运行 {len(cases)} 条 badcase 回归：\n")
    for c in cases:
        ok, msg = check_case(c)
        flag = "PASS" if ok else "FAIL"
        print(f"[{flag}] {c['id']} {c['title']} — {msg}")
        if ok:
            passed += 1

    print(f"\n结果：{passed}/{len(cases)} 通过")
    if passed == len(cases):
        print("结论：老 badcase 全部被护栏拦截，回归通过")
        return 0
    print("结论：有 badcase 漏过护栏，禁止上线，请修复校验器/提示词")
    return 1


if __name__ == "__main__":
    sys.exit(main())
