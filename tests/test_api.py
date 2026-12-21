"""端到端接口测试：隔离临时 DB，验证路由分发与无 Key 降级。"""
import pytest
from fastapi.testclient import TestClient

from src import main
from src.memory.repository import StudyRepository


@pytest.fixture
def client(tmp_path):
    original = main._repo
    main._repo = StudyRepository(tmp_path / "api.db")
    with TestClient(main.app) as c:
        yield c
    main._repo.close()
    main._repo = original


def test_health(client):
    d = client.get("/health").json()
    assert d["status"] == "ok"
    assert "model" in d


def test_status_initial(client):
    d = client.get("/status").json()
    assert d["questions"] == 0
    assert d["accuracy"] == 0.0


@pytest.mark.parametrize("msg,route", [
    ("进度", "status"),
    ("复习", "review"),
    ("A", "answer"),
    ("讲讲矩阵的逆", "teach"),
    ("Ⅲ典型错", "feedback"),
])
def test_chat_routes(client, msg, route):
    d = client.post("/chat", json={"message": msg}).json()
    assert d["route"] == route
    assert d["reply"]  # 永远有回复，不空
    assert d["trace_id"]


def test_chat_trace_id_unique(client):
    a = client.post("/chat", json={"message": "进度"}).json()["trace_id"]
    b = client.post("/chat", json={"message": "进度"}).json()["trace_id"]
    assert a != b


def test_web_index(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Study 教练" in r.text
