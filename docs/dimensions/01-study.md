# 📚 Study（已实现）

> 状态：✅ 最小闭环已跑通（六个模块完成、76 单测、2 条真实 badcase 回归通过）。唯一阻塞项：本机填真 Key 实测模型层。

## 定义（来自设计方案 §2）

| 项 | 内容 |
|---|---|
| 存量 | 可调用知识量 = 已掌握考点 + 已消化错题 |
| 流量 | 考点、掌握度、错题本、出题练习、正确率 |
| agent 角色 | 备考老师 |
| 数据来源 | 全在 agent 上完成（教学 + 出题做题 + 判对错 + 错题本），它自己读写 |

## 最小闭环（设计方案 §5.2，已实现）

主链：① 规划 → ② 出题 → ③ 答题+反馈 → ④ 错题本+变式

- **内环**：④ 的变式题 → 回到 ② 继续出，专攻薄弱点。
- **外环**：④ 的反馈（哪类题老错/老空）→ 回到 ① 调整考纲规划。

## 实现落点（代码在哪）

| 能力 | 文件 |
|---|---|
| 意图路由 / 判分归代码 | `src/agent/router.py`、`src/agent/actions.py`、`src/agent/validators.py` |
|  LLM 接入 / 三重熔断 / 提示词 | `src/agent/llm.py`、`loop.py`、`prompts.py` |
| 考纲加载与检索 | `src/knowledge/` |
| SQLite 存储 / 排期 / 快慢反馈 | `src/memory/` |
| 评测集与回归 | `src/eval/cases.json`、`run_eval.py` |
| Web / FastAPI 入口 | `web/index.html`、`src/main.py` |

## 下一步

1. 本机填 Key 实测完整闭环（讲 → 出题 → 答 → 复习），验收标准见 `docs/HANDOFF.md` §3 优先级 1。
2. 攒真实 badcase 进 `src/eval/cases.json`，改提示词前后各跑一次回归。

详细方法论与设计见 `docs/Study-Agent工程化设计-代码版.md`、`docs/Study教练-出题引擎系统提示词.md`。
