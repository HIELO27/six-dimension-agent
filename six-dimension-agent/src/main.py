"""
FastAPI 入口 —— 这一步先跑通 /health，下一阶段再挂 /chat。

启动：
    uvicorn src.main:app --reload --port 8000
或直接：
    python src/main.py
"""
from __future__ import annotations

import time

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from . import config

app = FastAPI(title="六维成长 Agent · Study", version="0.1.0")

_STARTED_AT = time.time()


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


@app.get("/")
def index():
    return JSONResponse(
        {
            "message": (
                "Study Agent 骨架已就绪。网页界面在下一阶段接入；"
                "先用 /health 探活。"
            )
        }
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", host="127.0.0.1", port=8000, reload=True)
