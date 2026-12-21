from src.knowledge.loader import load_segments
from src.knowledge.retrieve import retrieve

SEGMENTS = load_segments()


def test_segments_loaded():
    assert len(SEGMENTS) > 20
    assert any("矩阵" in s.title for s in SEGMENTS)
    assert any("公共科目" in s.source or "专业科目" in s.source for s in SEGMENTS)


def test_retrieve_hits_matrix():
    hits = retrieve("矩阵的逆", SEGMENTS)
    assert hits
    assert any("矩阵" in h.title for h in hits)


def test_retrieve_empty_returns_empty():
    # 检索不到就返回空，上层走兜底话术 —— 绝不硬编
    assert retrieve("zzzz不存在的考点zzzz", SEGMENTS) == []
