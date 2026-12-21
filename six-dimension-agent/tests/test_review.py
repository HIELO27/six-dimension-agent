from datetime import date

from src.memory.review import advance, is_mastered, next_review_date, next_stage

TODAY = date(2026, 12, 21)


def test_correct_advances_one_stage():
    assert next_stage(1, True) == 2
    assert next_stage(3, True) == 4


def test_wrong_resets_to_stage_one():
    assert next_stage(4, False) == 1


def test_stage_caps_at_five():
    assert next_stage(5, True) == 5
    assert is_mastered(5)
    assert not is_mastered(4)


def test_review_date_schedule():
    # 答对：stage2 -> 间隔 3 天（STAGES[1]）
    assert next_review_date(1, True, TODAY) == date(2026, 12, 24)
    # 答错：回到 stage1 -> 间隔 1 天
    assert next_review_date(4, False, TODAY) == date(2026, 12, 22)


def test_advance_returns_full_state():
    r = advance(2, True, TODAY)
    assert r == {
        "stage": 3,
        "next_review_date": date(2026, 12, 28),  # STAGES[2]=7
        "mastered": False,
    }
