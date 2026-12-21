from src.agent.validators import validate_quiz, validate_teach

GOOD_TEACH = """
识别信号：题目问矩阵可逆，先想行列式
解题路径：算 $|A|\\ne 0$
答案落点：$\\lvert A\\rvert \\ne 0$
干扰项归因：B 项把必要条件当充分
变式钩子：换成合同变换
秒杀结论：可逆等价于行列式非零
"""

GOOD_QUIZ = """
题干：设 A 为三阶矩阵，下列条件哪个是 A 可逆的充要条件
A. $|A|=0$
B. $\\lvert A\\rvert \\ne 0$
C. $A$ 的秩小于 3
D. $A$ 有零特征值
【答案】B
"""


def test_good_teach_passes():
    assert validate_teach(GOOD_TEACH).ok


def test_good_quiz_passes():
    assert validate_quiz(GOOD_QUIZ).ok


def test_bc01_fabrication_blocked():
    r = validate_teach(GOOD_TEACH + "\n这个考试里没有这种写法")
    assert not r.ok
    assert any("编考情" in e for e in r.errors)


def test_bc01_self_doubt_blocked():
    r = validate_teach(GOOD_TEACH + "\n我在纠结要不要讲这个")
    assert not r.ok


def test_bc02_contract_transpose_blocked():
    r = validate_teach(GOOD_TEACH + "\n合同变换写成 $P^{\\mathsf T}AP$")
    assert not r.ok


def test_unbalanced_latex_blocked():
    r = validate_teach(GOOD_TEACH.replace("$\\lvert A\\rvert \\ne 0$", "$\\lvert A\\rvert \\ne 0"))
    assert not r.ok


def test_missing_section_blocked():
    r = validate_teach(GOOD_TEACH.replace("秒杀结论：可逆等价于行列式非零", ""))
    assert not r.ok
    assert any("秒杀结论" in e for e in r.errors)


def test_quiz_missing_answer_line_blocked():
    r = validate_quiz(GOOD_QUIZ.replace("【答案】B", ""))
    assert not r.ok
    assert any("【答案】" in e for e in r.errors)


def test_quiz_missing_option_blocked():
    r = validate_quiz(GOOD_QUIZ.replace("D. $A$ 有零特征值", ""))
    assert not r.ok
