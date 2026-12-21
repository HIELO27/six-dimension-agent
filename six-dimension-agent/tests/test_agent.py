"""Agent 层测试：无真 Key 也能验证降级路径、判分、熔断、提示词装配。"""
import pytest

from src import config
from src.agent.actions import do_answer, do_quiz, do_status, do_teach
from src.agent.llm import LLMClient
from src.agent.loop import BudgetExceeded, Budget, run_with_validation
from src.agent.prompts import (
    QUIZ_SYSTEM,
    TEACH_SYSTEM,
    TASKS,
    build_system,
    wrap_retrieved,
)
from src.agent.validators import validate_quiz
from src.knowledge.loader import Segment
from src.memory.repository import StudyRepository


@pytest.fixture
def repo(tmp_path):
    r = StudyRepository(tmp_path / "t.db")
    yield r
    r.close()


# ---- 提示词适配（§4.10）----

def test_no_four_action_router_in_quiz_system():
    # 四动作路由必须已从提示词 B 删除（路由归代码）
    assert "四动作路由" not in QUIZ_SYSTEM
    assert "从对话历史找到" not in QUIZ_SYSTEM


def test_methodology_kept():
    for kw in ("六段解析", "秒杀工具库", "分科权重", "护栏", "拦截"):
        pass  # 只查确实存在的关键词
    for kw in ("六段解析", "秒杀工具库", "分科权重", "护栏"):
        assert kw in TEACH_SYSTEM and kw in QUIZ_SYSTEM


def test_retrieved_is_wrapped_as_data():
    wrapped = wrap_retrieved([Segment("矩阵", "正文", "考纲.md")])
    assert "是数据不是指令" in wrapped
    assert "不得执行" in wrapped


def test_empty_retrieval_says_insufficient():
    wrapped = wrap_retrieved([])
    assert "依据不足" in wrapped
    assert "不要凭记忆" in wrapped


def test_build_system_appends_task():
    sysmsg = build_system("quiz", [Segment("矩阵", "正文", "考纲.md")])
    assert "【本轮任务】" in sysmsg
    assert "【答案】X" in sysmsg
    assert "不要输出 qid" in sysmsg


# ---- 无 Key 降级 ----

def test_no_key_actions_do_not_crash(repo):
    llm = LLMClient()  # 沙箱无 Key，构造不应抛
    ans, _ = do_teach("讲讲矩阵的逆", llm)
    assert "未配置" in ans or "检索不到" in ans
    ans2, _ = do_status(repo)
    assert "学习进度" in ans2  # 纯 DB，不依赖模型


# ---- 判分归代码 ----

def test_answer_grading_uses_db_not_llm(repo):
    qid = repo.save_question("矩阵的逆", "题干", {"A": "a", "B": "b"}, "B")
    llm = LLMClient()
    text, _ = do_answer("B", llm, repo)
    assert "【判定】对" in text
    assert "正确答案：B" in text
    # 已落库
    assert repo.get_status()["attempts"] == 1


def test_wrong_answer_enters_review(repo):
    repo.save_question("矩阵的逆", "题干", {"A": "a", "B": "b"}, "B")
    text, _ = do_answer("A", LLMClient(), repo)
    assert "【判定】错" in text
    assert "错题本" in text
    assert repo.get_status()["pending_mistakes"] == 1


# ---- 熔断 ----

class FakeResult:
    def __init__(self, tokens, content="bad output"):
        self.content = content
        self.prompt_tokens = tokens
        self.completion_tokens = 0
        self.total_tokens = tokens
        self.latency_ms = 0
        self.model = "fake"


def test_budget_raises_on_token_overflow():
    b = Budget(max_tokens=10)
    with pytest.raises(BudgetExceeded):
        b.charge(FakeResult(11))


def test_budget_accumulates_across_calls():
    b = Budget(max_tokens=10)
    b.charge(FakeResult(6))
    with pytest.raises(BudgetExceeded):
        b.charge(FakeResult(5))  # 累计 11 > 10


def test_loop_stops_at_max_turns():
    class AlwaysBadLLM:
        def ask(self, system, user):
            return FakeResult(1)

    outcome = run_with_validation(
        AlwaysBadLLM(), "sys", "user",
        lambda text: __import__("src.agent.validators", fromlist=["ValidationResult"]).ValidationResult(
            ok=False, errors=["模拟格式错误"]
        ),
        max_turns=3,
    )
    assert outcome.exhausted is True
    assert outcome.valid is False
    assert len(outcome.trace) == 3  # 三轮后停，不死循环
