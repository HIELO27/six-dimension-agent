"""
仓储层 —— 把 DB 操作收口在这里，agent 层不直接写 SQL。

关键约定：
- qid 由代码生成（Q+日期+序号），不交给模型（§4.10 适配 1）
- 当前题存 meta.current_question_id，报答案时代码直接取，不翻对话历史（§4.10 适配 3）
- 快反馈：当场改这一条 attempt + 排期；慢反馈：错因进 feedback_pool，攒够 3 条再触发规则调整
"""
from __future__ import annotations

import json
import threading
from datetime import date, datetime, timedelta
from functools import wraps
from typing import Any

from .db import SCHEMA, connect
from .review import advance


def _today_str() -> str:
    return date.today().isoformat()


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _locked(method):
    """串行化会改库的写操作：连接跨线程共享，写必须加锁。"""
    @wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapper


class StudyRepository:
    def __init__(self, path=None):
        self._lock = threading.RLock()
        self.conn = connect(path)
        # 建表（幂等），传全新路径也能直接用
        with self._lock:
            self.conn.executescript(SCHEMA)
            self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ---- 题 ----

    def _next_qid(self) -> str:
        today = date.today().strftime("%Y%m%d")
        row = self.conn.execute(
            "SELECT value FROM meta WHERE key = ?", (f"qid_seq_{today}",)
        ).fetchone()
        seq = int(row["value"]) + 1 if row else 1
        self.conn.execute(
            "INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)",
            (f"qid_seq_{today}", str(seq)),
        )
        return f"Q{today}-{seq:03d}"

    @_locked
    def save_question(self, point: str, stem: str, options: dict[str, str], answer: str) -> str:
        """存一道题并设为当前题，返回 qid。"""
        qid = self._next_qid()
        self.conn.execute(
            "INSERT INTO questions(qid, point, stem, options, answer) VALUES (?,?,?,?,?)",
            (qid, point, stem, json.dumps(options, ensure_ascii=False), answer.upper()),
        )
        self.set_meta("current_question_id", qid)
        self.conn.commit()
        return qid

    def get_question(self, qid: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM questions WHERE qid = ?", (qid,)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["options"] = json.loads(d["options"])
        return d

    def get_current_question(self) -> dict[str, Any] | None:
        qid = self.get_meta("current_question_id")
        return self.get_question(qid) if qid else None

    # ---- meta ----

    def get_meta(self, key: str) -> str | None:
        row = self.conn.execute(
            "SELECT value FROM meta WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else None

    @_locked
    def set_meta(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (key, value)
        )
        self.conn.commit()

    # ---- 作答 + 排期 + 快/慢反馈 ----

    @_locked
    def record_attempt(
        self, qid: str, user_answer: str, correct: bool, category: str | None = None
    ) -> dict[str, Any]:
        """记一次作答：写 attempts、推进错题本排期、更新掌握度、错因入慢反馈池。"""
        q = self.get_question(qid)
        if not q:
            raise ValueError(f"题目不存在: {qid}")

        self.conn.execute(
            "INSERT INTO attempts(qid, user_answer, correct, category) VALUES (?,?,?,?)",
            (qid, user_answer.upper(), int(correct), category),
        )

        today = date.today()
        prev = self.conn.execute(
            "SELECT stage FROM mistakes WHERE qid = ?", (qid,)
        ).fetchone()
        cur_stage = int(prev["stage"]) if prev else 1
        state = advance(cur_stage, correct, today)
        status = "mastered" if state["mastered"] else "pending"
        self.conn.execute(
            """INSERT INTO mistakes(qid, point, stage, next_review_date, status, updated_at)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(qid) DO UPDATE SET
                 stage=excluded.stage,
                 next_review_date=excluded.next_review_date,
                 status=excluded.status,
                 updated_at=excluded.updated_at""",
            (
                qid,
                q["point"],
                state["stage"],
                state["next_review_date"].isoformat(),
                status,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )

        # 掌握度：答对 +0.1，答错 -0.05，钳在 [0,1]（这是可调参数，不是铁律）
        row = self.conn.execute(
            "SELECT mastery FROM study_state WHERE point = ?", (q["point"],)
        ).fetchone()
        prev_mastery = float(row["mastery"]) if row else 0.0
        new_mastery = _clamp(prev_mastery + (0.1 if correct else -0.05))
        self.conn.execute(
            """INSERT INTO study_state(point, mastery, updated_at) VALUES (?,?,?)
               ON CONFLICT(point) DO UPDATE SET mastery=excluded.mastery,
               updated_at=excluded.updated_at""",
            (q["point"], new_mastery, datetime.now().isoformat(timespec="seconds")),
        )

        # 慢反馈：只有答错且给了错因分类，才进池子等攒够 3 条
        if not correct and category:
            self.conn.execute(
                "INSERT INTO feedback_pool(qid, type, content) VALUES (?,?,?)",
                (qid, category, f"{q['point']} 错因 {category}"),
            )

        self.conn.commit()
        return {**state, "qid": qid, "point": q["point"], "mastery": new_mastery}

    # ---- 复习 / 进度 ----

    def get_due_mistakes(self, limit: int = 10) -> list[dict[str, Any]]:
        """查今天（含之前）到期的错题。拉取式：用户来问才触发。"""
        rows = self.conn.execute(
            """SELECT m.*, q.stem, q.options, q.answer
               FROM mistakes m JOIN questions q ON m.qid = q.qid
               WHERE m.status='pending' AND m.next_review_date <= ?
               ORDER BY m.next_review_date, m.id LIMIT ?""",
            (_today_str(), limit),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["options"] = json.loads(d["options"])
            out.append(d)
        return out

    def get_status(self) -> dict[str, Any]:
        total = self.conn.execute("SELECT COUNT(*) c FROM questions").fetchone()["c"]
        attempts = self.conn.execute("SELECT COUNT(*) c FROM attempts").fetchone()["c"]
        correct = self.conn.execute(
            "SELECT COUNT(*) c FROM attempts WHERE correct=1"
        ).fetchone()["c"]
        pending = self.conn.execute(
            "SELECT COUNT(*) c FROM mistakes WHERE status='pending'"
        ).fetchone()["c"]
        mastered = self.conn.execute(
            "SELECT COUNT(*) c FROM mistakes WHERE status='mastered'"
        ).fetchone()["c"]
        due = len(self.get_due_mistakes())
        mastery_rows = self.conn.execute(
            "SELECT point, mastery FROM study_state ORDER BY mastery DESC"
        ).fetchall()
        return {
            "questions": total,
            "attempts": attempts,
            "accuracy": round(correct / attempts, 3) if attempts else 0.0,
            "pending_mistakes": pending,
            "mastered": mastered,
            "due_now": due,
            "mastery_top": [dict(r) for r in mastery_rows[:5]],
        }

    # ---- 慢反馈消费 ----

    def unconsumed_feedback_count(self) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) c FROM feedback_pool WHERE consumed=0"
        ).fetchone()["c"]

    @_locked
    def consume_feedback(self) -> list[dict[str, Any]]:
        """攒够 3 条才一次性消费，返回被消费的条目。"""
        if self.unconsumed_feedback_count() < 3:
            return []
        rows = self.conn.execute(
            "SELECT * FROM feedback_pool WHERE consumed=0 ORDER BY id LIMIT 3"
        ).fetchall()
        ids = [r["id"] for r in rows]
        if ids:
            placeholders = ",".join("?" for _ in ids)
            self.conn.execute(
                f"UPDATE feedback_pool SET consumed=1 WHERE id IN ({placeholders})",
                ids,
            )
            self.conn.commit()
        return [dict(r) for r in rows]
