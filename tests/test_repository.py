"""存储层测试：用临时 DB，不碰真实 data/study.db。"""
import pytest

from src.memory.repository import StudyRepository


@pytest.fixture
def repo(tmp_path):
    r = StudyRepository(tmp_path / "test.db")
    yield r
    r.close()


def _make_question(repo, point="矩阵的逆"):
    return repo.save_question(
        point=point,
        stem="下列哪个是 A 可逆的充要条件",
        options={"A": "|A|=0", "B": "|A|≠0", "C": "秩小于3", "D": "有零特征值"},
        answer="B",
    )


def test_save_and_get_current_question(repo):
    qid = _make_question(repo)
    assert qid.startswith("Q")
    q = repo.get_current_question()
    assert q["qid"] == qid
    assert q["answer"] == "B"
    assert q["options"]["B"] == "|A|≠0"


def test_wrong_answer_creates_mistake_due_tomorrow(repo):
    from datetime import date, timedelta

    qid = _make_question(repo)
    r = repo.record_attempt(qid, "A", False, category="Ⅲ")
    assert r["stage"] == 1
    assert r["mastered"] is False
    assert r["next_review_date"] == date.today() + timedelta(days=1)
    # 答错后明天才复习 —— 今天到期队列应为空
    assert repo.get_due_mistakes() == []
    # 把日期改成今天，验证到期查询确实能拉取到
    repo.conn.execute(
        "UPDATE mistakes SET next_review_date=? WHERE qid=?",
        (date.today().isoformat(), qid),
    )
    repo.conn.commit()
    due = repo.get_due_mistakes()
    assert len(due) == 1 and due[0]["qid"] == qid
    # 慢反馈攒了 1 条，还不够 3，不触发
    assert repo.consume_feedback() == []


def test_correct_answer_advances_stage(repo):
    qid = _make_question(repo)
    repo.record_attempt(qid, "A", False)          # stage=1，mastery 钳在 0
    r = repo.record_attempt(qid, "B", True)       # stage -> 2
    assert r["stage"] == 2
    assert r["mastery"] == pytest.approx(0.1)     # clamp(0-0.05)=0，再 +0.1


def test_mastery_after_five_correct(repo):
    qid = _make_question(repo)
    for _ in range(5):
        r = repo.record_attempt(qid, "B", True)
    assert r["mastered"] is True
    assert r["stage"] == 5
    assert repo.get_due_mistakes() == []  # 已掌握，不再进复习队列


def test_slow_feedback_consumed_at_three(repo):
    for i in range(3):
        qid = _make_question(repo, point=f"考点{i}")
        repo.record_attempt(qid, "A", False, category="Ⅰ")
    assert repo.unconsumed_feedback_count() == 3
    consumed = repo.consume_feedback()
    assert len(consumed) == 3
    assert repo.unconsumed_feedback_count() == 0


def test_status_summary(repo):
    qid = _make_question(repo)
    repo.record_attempt(qid, "A", False)
    s = repo.get_status()
    assert s["questions"] == 1
    assert s["attempts"] == 1
    assert s["accuracy"] == 0.0
    assert s["pending_mistakes"] == 1
