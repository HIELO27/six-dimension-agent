"""
SQLite 连接与建表 —— 单文件 data/study.db，零外部依赖。

设计依据 §4.6：questions / attempts / mistakes / feedback_pool / study_state，
外加 meta 表存 current_question_id（§4.10 第 3 条：当前题由代码维护，不靠对话历史）。
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from ..config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    qid         TEXT UNIQUE NOT NULL,
    point       TEXT NOT NULL,
    stem        TEXT NOT NULL,
    options     TEXT NOT NULL,          -- JSON: {"A": "...", ...}
    answer      TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS attempts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    qid         TEXT NOT NULL,
    user_answer TEXT NOT NULL,
    correct     INTEGER NOT NULL,
    category    TEXT,                   -- Ⅰ / Ⅱ / Ⅲ
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS mistakes (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    qid              TEXT NOT NULL UNIQUE,
    point            TEXT NOT NULL,
    stage            INTEGER NOT NULL DEFAULT 1,
    next_review_date TEXT NOT NULL,     -- YYYY-MM-DD
    status           TEXT NOT NULL DEFAULT 'pending',  -- pending / mastered
    created_at       TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at       TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS feedback_pool (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    qid        TEXT,
    type       TEXT NOT NULL,
    content    TEXT NOT NULL,
    consumed   INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS study_state (
    point      TEXT PRIMARY KEY,
    mastery    REAL NOT NULL DEFAULT 0.0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_mistakes_due ON mistakes(next_review_date);
"""


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    p = Path(path or DB_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    # check_same_thread=False：FastAPI 同步 endpoint 跑在线程池，连接是进程级单例，
    # 必须允许跨线程使用；并发写由 repository 层的锁串行化。
    conn = sqlite3.connect(str(p), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path: str | Path | None = None) -> sqlite3.Connection:
    """建表（幂等）。返回连接，调用方负责 close。"""
    conn = connect(path)
    conn.executescript(SCHEMA)
    conn.commit()
    return conn
