import pytest

from src.agent.router import Intent, extract_answer, route


@pytest.mark.parametrize("text", ["A", "选B", "我选C", "答案是D", "d。", "  B  "])
def test_answer(text):
    assert route(text) == Intent.ANSWER


@pytest.mark.parametrize("text", ["这题Ⅲ典型错", "蒙对的", "空着", "II类", "看错了"])
def test_feedback(text):
    assert route(text) == Intent.FEEDBACK


@pytest.mark.parametrize("text", ["复习", "来道变式", "今天复习啥", "回顾一下"])
def test_review(text):
    assert route(text) == Intent.REVIEW


@pytest.mark.parametrize("text", ["进度", "我掌握多少", "面板", "错题本"])
def test_status(text):
    assert route(text) == Intent.STATUS


@pytest.mark.parametrize("text", ["出题", "考我", "来一道", "测我", "出道题"])
def test_quiz(text):
    assert route(text) == Intent.QUIZ


@pytest.mark.parametrize("text", ["讲讲矩阵的逆", "你好", "什么是行列式", ""])
def test_teach_fallback(text):
    assert route(text) == Intent.TEACH


def test_review_beats_quiz_when_both_match():
    # "来道变式题" 同时含 review(变式) 和 quiz(题)，review 必须优先
    assert route("来道变式题") == Intent.REVIEW


def test_extract_answer():
    assert extract_answer("选B") == "B"
    assert extract_answer("讲讲矩阵") is None
