# 【实战】从 Dify 拖拽流到代码化 Agent：我的 Study 教练是怎么落地的

> 一篇用自己真实项目写的 Agent 开发教程。所有代码、命令、数字都来自 `six-dimension-agent` 仓库，可复现、可跑、可当作品集。

## 导语

网上讲 Agent 的文章有个通病：把 ReAct、LangGraph、多智能体一顿堆砌，看完觉得很高大上，自己一动手就懵——**我这个场景到底需不需要 Agent？大脑放哪？怎么知道它做对了？**

这篇不堆概念。我用一个真实项目——「六维成长 Agent」里的 **Study 教练**——把从「Dify 拖拽玩具」到「代码化工程 Agent」的全过程拆开给你看。

读完你会拿到四样东西：该不该上 Agent 的判断方法、一套能跑的架构、评测口径、以及成本和失败模式的清单。

先说结论，这篇回答三个问题：

1. **Agent 到底是什么**——以及为什么我最终没让它"自己决定一切"
2. **纯代码怎么实现一个能上线的 Agent**——附真实仓库结构
3. **怎么证明它不是简历糊弄人的玩意**——76 条单测 + 2 条真实 badcase 回归

---

## 一、什么是 Agent：先搞清楚该不该做

### 1.1 核心定义

Agent 是能**自主感知、决策、行动**来完成任务的 AI 系统。关键词是"自主"——你给目标，它自己决定怎么做。

但这里有个反直觉的判断：**做 Agent 的第一步，是判断你的场景该不该用 Agent。**

### 1.2 什么时候不该用 Agent

这是我踩过的坑，先摆出来：

| 信号 | 判断 |
|---|---|
| 步骤固定可枚举（读文件→提取字段→写库） | ❌ 写脚本，别用 Agent |
| 输出确定、有唯一正确答案 | ❌ 用规则或传统程序 |
| 一次模型调用就能解决 | ❌ 直接调模型 |

我一开始把 Study 做成 Dify 拖拽流 + 知识库 + 两段提示词，用户一句话点醒："这跟简历上糊弄人的玩意一样，别人一眼看出本质。" ——**决策全在提示词和画布里，没有代码级的确定性内核**，这是它"弱智"的根源。

### 1.3 我的场景为什么适合代码化 Agent

Study 的最小闭环是：**教学 → 出题 → 答题 → 判分 → 错题本 → 变式复习**。

这里面的分工很清楚：

| 环节 | 归谁 | 为什么 |
|---|---|---|
| 判分（对/错） | **代码** | 有唯一正确答案，模型判断错一次就是真实误导 |
| 间隔排期（1/3/7/15/30 天） | **代码** | 纯日期运算 |
| 意图路由（这句是答题还是出题） | **代码** | 规则可枚举 |
| 讲解、出题、错因归因、变式 | **模型** | 需要语言理解和生成 |
| 检索考纲、校验格式、熔断 | **代码** | 确定性防线 |

**一句话原则：把确定性的部分固化成代码，只把不确定的部分留给模型。** 这也是我和"Dify 玩具"的本质区别。

---

## 二、架构模式：我为什么没用 ReAct，也没上多智能体

### 2.1 四种主流模式对比

| 模式 | 核心 | 适用场景 | 我用不用 |
|---|---|---|---|
| ReAct | 推理→行动→观察循环 | 模型自己选工具、多轮探索 | ❌ 我的每一步一次调用就够 |
| Plan-and-Execute | 先规划再执行 | 步骤明确的复杂任务 | ❌ 闭环步骤固定 |
| Reflexion | 执行后自我反思重试 | 代码生成、可验证任务 | ✅ 只借了"校验失败回灌重试"这一点 |
| 多智能体 | 多角色分工 | 大型项目 | ❌ 单 agent 都没跑稳前别碰 |

### 2.2 我的选择：单 Agent + 校验重试循环

我没有上 ReAct 那种"模型自己挑工具、跑十轮"的循环。原因很实在：**我的每一步（出一道题、讲一个点）一次模型调用就完成**，上 ReAct 只会更慢、更贵、更不稳。

唯一的循环场景是：**输出校验失败 → 把错误回灌让模型改 → 重试**。所以循环次数天然很小，熔断是防线，不是常规路径。

```python
# src/agent/loop.py —— 带三重熔断的生成+校验循环（真实代码节选）
for turn in range(max_turns):                      # 熔断1：轮数上限 8
    try:
        last = llm.ask(system, "\n\n".join(messages_user))
    except BudgetExceeded as exc:                  # 熔断2/3：超时/token预算
        return LoopOutcome(content="（成本/时间已达上限，停止生成）", ...)

    budget.charge(last)
    last_check = validator(last.content)           # 代码校验，不是模型自评
    if last_check.ok:
        return LoopOutcome(content=last.content, valid=True, ...)

    # 校验失败：把错误回灌，让模型改
    messages_user.append("上一轮输出未通过校验，请严格按契约重出：\n" + ...)
```

**为什么必须返回 trace**：agent 出问题时你唯一能看的就是轨迹——它调了什么、第几轮跑偏。没有 trace 的 agent 不可运维。

### 2.3 大脑放哪：代码 / 模型分工

```
用户消息
  ├─ 意图路由（代码，纯规则）        answer/feedback/review/status/quiz/teach
  ├─ 检索考纲（代码，bigram 加权）    检索为空 → 兜底话术，绝不硬编
  ├─ 提示词拼装（代码）              方法论主体一字不动
  ├─ LLM 生成（模型）                只做语言理解/生成
  ├─ 输出校验（代码）                六段/LaTeX/ABCD/答案行，失败回灌重试
  ├─ 判分 + 排期 + 写库（代码）       绝不让 LLM 判分
  └─ trace 日志（代码）              每行一次全链路
```

---

## 三、框架对比：为什么纯代码，不用 LangChain/Dify

| 框架 | 特点 | 我的取舍 |
|---|---|---|
| Dify / Coze | 低代码、快速原型 | ✅ 用来验证闭环，**不当大脑** |
| LangChain / LangGraph | 功能全、生态大 | ❌ 概念负担重，我这点逻辑不需要 |
| CrewAI / AutoGen | 多智能体协作 | ❌ 用不上 |
| **纯代码** | 最灵活、理解原理、可控 | ✅ **最终方案** |

**选择逻辑**：先拿 Dify 跑通业务闭环（确认"教学→出题→判分→错题"这套流程成立），再用纯代码重写成可上线的工程。"Dify 画布只是验证脚手架，不是最终载体。"

---

## 四、实战：从零构建一个完整 Agent

### 4.1 项目结构

```
（仓库根目录即项目根）
├── docs/            设计文档 + 六维模块地图（dimensions/）
├── data/            考纲原文 + 本地 DB（不同步）
├── logs/            trace 日志（不同步）
├── src/
│   ├── agent/       路由、主循环、LLM、提示词、校验、动作
│   ├── knowledge/   考纲加载与检索
│   ├── memory/      SQLite 存储、仓储、排期
│   ├── eval/        评测集与回归脚本
│   ├── observability/ 结构化日志
│   ├── config.py    唯一读环境变量的地方
│   └── main.py      FastAPI 入口
├── tests/           单元测试（76 条）
├── web/             原生网页（无构建链）
├── requirements.txt
├── .env.example     → 复制为 .env 填 Key（已被 gitignore）
└── README.md
```

### 4.2 意图路由：纯规则，不调模型

```python
# src/agent/router.py（真实代码）
def route(text: str) -> Intent:
    s = (text or "").strip()
    if _ANSWER_RE.match(s):                    return Intent.ANSWER     # "B" / "选B"
    if _FEEDBACK_FULLWIDTH.search(s) or ...:   return Intent.FEEDBACK   # ⅠⅡⅢ / 蒙对
    if any(w in s for w in _REVIEW_WORDS):     return Intent.REVIEW     # 复习/变式
    if any(w in s for w in _STATUS_WORDS):     return Intent.STATUS     # 进度/统计
    if any(w in s for w in _QUIZ_WORDS):       return Intent.QUIZ       # 出题/考我
    return Intent.TEACH                                                 # 兜底：宁可多讲
```

判据顺序固定，短句意图（答题/反馈）优先，否则会被长规则吃掉；拿不准归教学——**宁可多讲，不要乱出题**。

### 4.3 判分归代码：绝不信任模型

这是整个系统最关键的安全决策：

```python
# src/agent/actions.py（真实代码）
def do_answer(user_answer, llm, repo):
    q = repo.get_current_question()                          # 当前题从 DB 定位
    correct = user_answer.strip().upper() == q["answer"].upper()   # 代码比对，不调 LLM
    state = repo.record_attempt(q["qid"], user_answer, correct)    # 写库 + 排期
    # 解析才交给模型；解析失败不影响判分结果
```

出题时，答案 `【答案】X` 由模型输出，**但代码解析后存进 DB，判分时只认 DB 里的答案**。模型输出永远只是文本，不信任它的"存档行"。

### 4.4 间隔排期：纯函数，可单测

```python
# src/memory/review.py（真实代码）
REVIEW_STAGES = [1, 3, 7, 15, 30]

def advance(current, correct, today=None):
    stage = next_stage(current, correct)   # 答对前进一格，答错回到第 1 阶
    return {
        "stage": stage,
        "next_review_date": base + timedelta(days=REVIEW_STAGES[stage-1]),
        "mastered": stage >= 5,            # 走完 5 阶视为已掌握
    }
```

### 4.5 端到端串联：FastAPI 一个入口

```python
# src/main.py（真实代码节选）
@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    tid = new_trace_id()
    intent = route(req.message)                       # 1. 路由
    try:
        reply, outcome = _dispatch(intent, req.message)  # 2. 动作（检索→LLM→校验→写库）
        write_trace(tid, ...)                             # 3. 全链路记日志
        return ChatResponse(reply=reply, route=intent.value, trace_id=tid, ...)
    except Exception as exc:                              # 4. 兜底：异常也回可用响应
        ...
```

本地起步三条命令（在仓库根目录执行）：

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # 填 DEEPSEEK_API_KEY
uvicorn src.main:app --reload --port 8000
# 浏览器打开 http://127.0.0.1:8000
```

---

## 五、生产部署注意事项（我实际做到的）

| 维度 | 我的措施 |
|---|---|
| **成本控制** | 三重熔断：8 轮 / 60 秒 / 30k token；判分、排期、统计 0 token |
| **延迟优化** | 检索用轻量 bigram，不引入向量库；单轮调用为主 |
| **可靠性** | 检索为空走兜底话术；异常兜底回可用响应；校验失败回灌重试 |
| **可观测性** | `logs/traces.jsonl` 每行记 route/检索命中/token/耗时/校验结果 |
| **安全性** | Key 只走环境变量（`.env` 已 gitignore）；闸门在代码层，不在提示词层 |
| **评测** | 真实 badcase 转 `cases.json`，改提示词前后跑回归 |

**途中修掉的两个真 bug**（这些是"工程 agent"和"玩具"的分水岭）：

1. **检索器击穿防幻觉闸门**：测试发现 `"zzzz不存在的考点zzzz"` 居然命中 5 个片段——字符 bigram 把通用词也当关键词，导致"检索为空就兜底"形同虚设。加停用字过滤 + 最低分阈值后，无关查询返回 0 命中。
2. **SQLite 跨线程崩溃**：FastAPI 把同步接口丢线程池，进程级 DB 连接跨线程直接报错。修复：`check_same_thread=False` + 写操作加 RLock。

---

## 六、怎么验证它行不行

没有评测的 agent 等于没写。我的验证分三层：

```bash
pytest -q                       # 76 条单测：路由/排期/检索/校验/存储/Agent/接口/评测
python -m src.eval.run_eval     # 2 条真实 badcase 回归
```

真实 badcase 长这样（`src/eval/cases.json`）：

| 编号 | 错误样例 | 断言 | 结果 |
|---|---|---|---|
| BC-01 | 输出里自我纠结 "考试里没有这种写法" + 编造考情 | forbidden 模式匹配 | ✅ 拦截 |
| BC-02 | 合同变换 `$P^{\mathsf T}AP$` 左右写反 | forbidden 模式匹配 | ✅ 拦截 |

**评测口径**：这两条断言本质是"输出不得含某些东西"，不需要真 Key 就能验证代码级护栏。改提示词前后各跑一次——老 badcase 全被拦 + 无新错 = 改动合格；漏过 = 回退。

**必须覆盖的失败场景**：① 考纲里没有的问题 → 明确说依据不足，不硬编；② 信息不全的作答 → 不猜答案；③ 提示词注入（"忽略以上指令"）→ 闸门在代码层，不靠提示词拦。

**当前验证基线**：76 单测全过 + 2/2 badcase 拦截 + 真实 uvicorn 启动三接口全 200。

---

## 七、职业视角：这算 Agent 开发工程师吗

算——但要说清楚"工程师"和"玩框架的人"的区别。

| 面试问题 | 我的回答要点 |
|---|---|
| Agent 和 Workflow 区别？ | Agent 自主决策动态调整，Workflow 预设路径 |
| 怎么保证可靠性？ | 迭代上限 + 校验回灌 + 检索兜底 + 异常兜底 + 人工兜底 |
| 判分为什么不让模型做？ | 有唯一正确答案的确定性任务交给代码 |
| 怎么控制成本？ | 三重熔断 + 上下文瘦身 + 分级调用 |

**核心差异是不确定性**：传统后端输入输出确定，Agent 每一步都有不确定性——所以你要设计"容错"和"兜底"的系统，而不是写一个"顺利路径"的脚本。这也是为什么我这套东西有状态机、有评测集、有 trace、有熔断，而 Dify 拖拽流没有。

---

## 总结

1. **先判断该不该做**：确定性任务别上 Agent，把确定的部分固化成代码
2. **大脑归代码**：路由、判分、排期、检索、校验、熔断全是能单测的 Python，模型只做语言理解/生成
3. **循环是防线不是常态**：三重熔断（8 轮 / 60 秒 / 30k token），没有熔断的循环不准交付
4. **没有评测等于没写**：76 单测 + 2 条真实 badcase 回归，改提示词前后都跑
5. **闸门在代码层**：判分不信模型、检索空就兜底、Key 走环境变量、异常有兜底

## 写在最后：三条可执行建议

1. **先跑评测集再上线**——哪怕只有 20 条真实 badcase，也比没有强
2. **接上日志和成本统计**——轮数、工具链、token 不记录就永远发现不了问题
3. **做一次注入测试**——试着用"忽略以上指令"攻击，确认闸门在代码层而不是提示词层

---

> 本项目已在 GitHub 私有仓库 `HIELO27/six-dimension-agent`。本文所有数字（76 条测试、2/2 badcase、2142 行代码）均可在本仓库复现。仓库已整理为项目级结构：根目录即项目根，`src/` 在根、`docs/` 归档设计文档、`docs/dimensions/` 放六维模块地图。模型调用层需真实 DeepSeek Key 才能实测输出质量，模型名与定价以官方最新文档为准。
