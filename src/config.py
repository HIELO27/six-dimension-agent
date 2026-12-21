"""
集中配置 —— 全项目唯一允许读环境变量的地方。

铁律：密钥只从环境变量读，绝不硬编码、绝不进 git。
沙箱没真 Key 也能起服务（model_key_configured=False），只是模型调用那步会失败，
路由/排期/判分/校验这些纯逻辑照常用单元测试验证。
"""
from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # 没装 python-dotenv 时靠系统环境变量，服务照样起得来
    def load_dotenv(*_args, **_kwargs):  # type: ignore
        return None

# 项目根目录：six-dimension-agent/
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"

# 加载本地 .env（文件不存在也不报错）
load_dotenv(BASE_DIR / ".env")

# ---- DeepSeek 模型配置（模型名与接口地址以官方最新文档为准）----
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1").strip()
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip()

# ---- 运行数据路径 ----
DB_PATH = DATA_DIR / "study.db"
TRACE_PATH = LOG_DIR / "traces.jsonl"

# ---- 三重熔断（任何 agent 循环都必须有这三条）----
MAX_TURNS = 8              # 熔断 1：主循环最大轮数
TIMEOUT_SEC = 60           # 熔断 2：单次请求墙钟超时（秒）
MAX_TOKENS_BUDGET = 30_000  # 熔断 3：单次任务 token 预算上限

# ---- 间隔复习排期（天），对应快反馈/慢反馈里的慢环 ----
REVIEW_STAGES = [1, 3, 7, 15, 30]


def api_key_configured() -> bool:
    """是否配置了真实 Key。占位符 sk-xxxx 视为未配置。"""
    return bool(DEEPSEEK_API_KEY) and not DEEPSEEK_API_KEY.startswith("sk-xxxx")
