"""
FastAPI 入口 —— 端到端串联：路由 → 动作 → 校验 → 写库 → trace。

启动：
    uvicorn src.main:app --reload --port 8000
或直接：
    python src/main.py
"""
from __future__ import annotations

import time

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config
from .agent import actions
from .agent.llm import LLMClient
from .agent.router import Intent, extract_answer, route
from .memory.repository import StudyRepository
from .observability.logger import new_trace_id, write_trace

app = FastAPI(title="六维成长 Agent · Study", version="0.2.0")

_STARTED_AT = time.time()

# 进程级单例：仓库与 LLM 客户端（DB 单文件，轻量；无需每请求重建）
_repo = StudyRepository()
_llm = LLMClient()


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"  # 预留：多会话隔离，当前版本单用户


class ChatResponse(BaseModel):
    reply: str
    route: str
    trace_id: str
    retrieved: int = 0
    tokens: int = 0
    latency_ms: int = 0


@app.get("/health")
def health():
    """存活探针：不碰模型、不碰 DB，永远快速返回。"""
    return {
        "status": "ok",
        "service": "study-agent",
        "model_key_configured": config.api_key_configured(),
        "model": config.DEEPSEEK_MODEL,
        "uptime_sec": round(time.time() - _STARTED_AT, 1),
    }


def _dispatch(intent: Intent, message: str):
    """按意图调用对应动作，返回 (reply, outcome)；检索数从 outcome 读。"""
    if intent == Intent.ANSWER:
        ans = extract_answer(message) or message.strip().upper()
        return actions.do_answer(ans, _llm, _repo)
    if intent == Intent.FEEDBACK:
        return actions.do_feedback(message, _llm, _repo)
    if intent == Intent.REVIEW:
        return actions.do_review(_llm, _repo)
    if intent == Intent.STATUS:
        return actions.do_status(_repo)
    if intent == Intent.QUIZ:
        return actions.do_quiz(message, _llm, _repo)
    # teach 兜底
    return actions.do_teach(message, _llm)


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    tid = new_trace_id()
    t0 = time.time()
    intent = route(req.message)

    try:
        reply, outcome = _dispatch(intent, req.message)
        retrieved = outcome.retrieved if outcome is not None else 0
        status = "ok" if outcome is None or outcome.valid else "degraded"
        validator_ok = None if outcome is None else outcome.valid
        llm_calls = 0 if outcome is None else len(outcome.trace)
        in_tok = 0 if outcome is None or outcome.last_result is None else outcome.last_result.prompt_tokens
        out_tok = 0 if outcome is None or outcome.last_result is None else outcome.last_result.completion_tokens
        error = None
    except Exception as exc:  # 兜底：任何异常都要回一个可用响应 + 记 trace
        reply = f"（服务内部错误，已记录：{type(exc).__name__}）"
        status, validator_ok, llm_calls = "error", None, 0
        in_tok = out_tok = retrieved = 0
        error = f"{type(exc).__name__}: {exc}"

    latency_ms = int((time.time() - t0) * 1000)
    write_trace(
        tid,
        user_input=req.message,
        route=intent.value,
        retrieved_count=retrieved,
        llm_calls=llm_calls,
        input_tokens=in_tok,
        output_tokens=out_tok,
        latency_ms=latency_ms,
        validator_ok=validator_ok,
        final_status=status,
        error=error,
    )
    return ChatResponse(
        reply=reply,
        route=intent.value,
        trace_id=tid,
        retrieved=retrieved,
        tokens=in_tok + out_tok,
        latency_ms=latency_ms,
    )


@app.get("/status")
def status():
    """直接读 DB 的状态快照，给网页侧栏用。"""
    return _repo.get_status()


# 静态网页挂载在最后（根路径交给 index.html）
app.mount("/", StaticFiles(directory=config.BASE_DIR / "web", html=True), name="web")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", host="127.0.0.1", port=8000, reload=True)
