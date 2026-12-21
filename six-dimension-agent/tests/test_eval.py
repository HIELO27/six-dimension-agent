"""评测脚本自身的测试：保证回归门禁逻辑不被改坏。"""
from src.eval.run_eval import check_case, load_cases


def test_cases_loaded():
    cases = load_cases()
    assert len(cases) >= 2
    ids = {c["id"] for c in cases}
    assert {"BC-01", "BC-02"} <= ids


def test_all_badcases_blocked():
    for c in load_cases():
        ok, _ = check_case(c)
        assert ok, f"{c['id']} 护栏漏过"


def test_clean_output_passes_checker():
    # 干净输出应通过 teach 校验（证明护栏不是一味全拦）
    from src.agent.validators import validate_teach

    good = (
        "识别信号：看到可逆想行列式\n解题路径：算 $\\lvert A\\rvert$\n"
        "答案落点：$\\lvert A\\rvert \\ne 0$\n干扰项归因：B 项搞反条件\n"
        "变式钩子：反着问\n秒杀结论：可逆等价于行列式非零"
    )
    assert validate_teach(good).ok
