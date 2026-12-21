# Study 教练 · Dify Chatflow 配置清单（双环完整版）

> 用途：照着这份清单在 Dify 里把 Study 教练搭出来。精确到每个节点填什么、连到哪、变量怎么引用。  
> 你已经会的（建应用、接 DeepSeek、建知识库）一句带过，重点放在**节点配置和双环逻辑**。  
> 认功能不认字：Dify 版本不同按钮名字会变，按括号里的英文/意思找。

---

## 0. 先看清你要搭出来的东西（画布全图）

```
开始(用户说话)
   │
   ▼
知识检索(查考纲)  ──────────────┐  ← 一次检索，后面所有节点共用这份考纲
   │                            │
   ▼                            │
问题分类器(判断你想干嘛)          │
   ├─教学──→ 教学讲解LLM ────────┤→ 回答
   ├─出题──→ 命题LLM →[提取qid]→[写变量]──────→ 回答
   ├─答题──→ 判分LLM →[推进stage]→[写错题本]──→ 回答
   ├─反馈──→ 归档LLM →[算next_date]→[写错题本]→ 回答(附即时变式)
   ├─复习──→ [筛选到期错题]→ 变式LLM →[提取qid]→[写变量]→ 回答
   └─面板──→ 面板LLM ───────────┤→ 回答
                                  │
   ┌──────────────────────────────┘
   │  外环：命题/复习时把「错题本考点分布 + 慢反馈池」喂给命题LLM → 自动补薄弱点
   │  内环：错题 → 变式题 → 回到「答题」分支，专攻这一条
   ▼
（回到用户，下一轮）
```

**两种环怎么落地，先记住：**

- **内环** = 错题进本 → 到点出它的变式题 → 你答 → 答对推进间隔、答错退回第 1 天。
- **外环** = 每次出题/复习前，把「错题集中在哪些考点 + 你说过哪些建议没用」塞进命题提示词，它下次优先补这块。

---

## 1. 建应用 + 会话变量

### 1.1 应用

- 类型：**对话流 Chatflow**（不是普通对话）
- 名字：`Study 教练`
- 模型供应商 DeepSeek 已接好，模型选 `deepseek-chat`

### 1.2 会话变量（右上角「会话变量 / Conversation Variables」）

| 变量名                | 类型            | 初值   | 存什么                                                |
| ------------------ | ------------- | ---- | -------------------------------------------------- |
| `current_question` | String        | 空    | 当前这道题全文（题干+选项+答案+六段解析+存档行），判分和变式都读它                |
| `current_qid`      | String        | 空    | 当前题的唯一编号，用来把「答对/答错」对回错题本那一条                        |
| `mistake_log`      | Array[Object] | `[]` | 错题本，每条含 qid/point/type/reason/hook/stage/next_date |
| `feedback_pool`    | Array[String] | `[]` | 慢反馈池（"题偏难""建议没用"这类攒着，够 3 条才改规则）                    |
| `study_stock`      | Number        | `0`  | 存量：已掌握考点 + 已消化错题                                   |
| `study_flow`       | Number        | `0`  | 流量：做题数                                             |
| `last_plan`        | String        | 空    | 上一轮规划，外环据此调整                                       |

> 新建 Array[Object] 变量时，如果界面不让直接给初值，留空即可，代码节点会处理。

---

## 2. 画布连线总表

| 从      | 到                           | 说明                 |
| ------ | --------------------------- | ------------------ |
| 开始     | 知识检索                        | 用 `sys.query` 检索考纲 |
| 知识检索   | 问题分类器                       | 带检索结果分流            |
| 分类器·教学 | 教学讲解 → 回答①                  |                    |
| 分类器·出题 | 命题 → 提取题号 → 写变量 → 回答②       |                    |
| 分类器·答题 | 判分 → 推进间隔 → 写错题本 → 回答③      |                    |
| 分类器·反馈 | 归档 → 算复习日 → 写错题本 → 回答④      |                    |
| 分类器·复习 | 筛到期 → 变式 → 提取题号 → 写变量 → 回答⑤ |                    |
| 分类器·面板 | 面板 → 回答⑥                    |                    |

---

## 3. 逐节点配置卡（照抄）

下面 `{{ }}` 里的，在输入框敲 `/` 从弹出列表里选，别手打。

---

### N1 开始（Start）

- 系统输入 `sys.query`（用户这句话）、`sys.conversation_id` 自带，不用配。

---

### N2 知识检索（Knowledge Retrieval）

- 检索知识库：选你建好的 `Study-考纲教材`（经济模式，DeepSeek 无 Embedding 时选这个）
- 查询变量：`{{sys.query}}`
- 检索条数：3~5
- 输出变量记为 `检索结果`，后面所有 LLM 的【考纲依据】都插入它。

---

### N3 问题分类器（Question Classifier）

- 模型：`deepseek-chat`
- **分类指令**（整段贴进去）：

```
你在判断用户这句话想干嘛。只分下面 6 类，按判别规则选最像的一类。

教学 teach：用户要你讲某个知识点、某个考点、"这是什么意思""讲讲X"。
出题 quiz：用户要题、"出题""检测""来一道/一套""考我"。注意：只要还没给出答案，就算出题。
答题 answer：用户给出答案或解题过程（A/B/C/D、选X、一段推导）。注意：这是答题，不是报分类。
反馈 feedback：用户报题号并给出 Ⅰ/Ⅱ/Ⅲ 之一（蒙对/空着/典型错），例如"第3题 Ⅲ""2题 Ⅱ"；或者用户在评价你的出题/建议（"太难了""这建议没用"）。
复习 review：用户要复习、重做、变式、"把错题再来一遍""该复习什么了"。
面板 status：用户要看进度、状态、面板、"我现在怎么样"。

判别优先级：如果句子里有 Ⅰ/Ⅱ/Ⅲ 或"蒙对/空着/典型" → feedback；有明确答案内容 → answer；其余按关键词判断。拿不准时按字面意思选最接近的一类。
```

- 6 个类别名：`teach` / `quiz` / `answer` / `feedback` / `review` / `status`

---

### N4 教学讲解（LLM，teach 分支）

- 模型：`deepseek-chat`，温度 0.3
- **SYSTEM**：用《Study教练-出题引擎系统提示词》全文（含六段解析、难度校准、护栏），把最下面【考纲依据】那行替换为 `/` 插入 `{{检索结果}}`。若只想讲不考，末尾加一句："本轮只讲懂，不出题。"
- **USER**：`{{sys.query}}`
- 输出连到 **回答①**，内容 `{{教学讲解.text}}`

---

### N5 命题（LLM，quiz 分支）

- 模型：`deepseek-chat`，温度 0.5
- **SYSTEM**：《Study教练-出题引擎系统提示词》全文，【考纲依据】插 `{{检索结果}}`，并在末尾追加这段（外环关键）：

```
【本次出题额外指令】
错题本在下面，你自己数一下集中在哪些考点，优先补这些：{{mistake_log}}
用户攒下的慢反馈：{{feedback_pool}}
→ 优先补错题集中的考点；慢反馈里对"难度"的意见要采纳，但每轮只调一点，不要大改。

【输出格式，必须遵守】
1. 先只出题：题号 + 题干 + 4 个选项（A/B/C/D）。公式用 LaTeX（$...$ / $$...$$）。
2. 用户答完前，不要显示解析。把六段解析放到最后，用一行【解析在下方，答完再看】隔开。
3. 最末尾另起一行写存档行，格式严格如下（给程序读的，别改字）：
【存档】qid=Q<年月日><两位序号>|point=<考点>|answer=<正确选项ABCD>
```

- **USER**：`{{sys.query}}`
- → 接 N6 提取题号

---

### N6 提取题号（代码节点 Code，Python）

- 输入变量：`quiz_text`（String）= `{{命题.text}}`
- 代码：

```python
import re
def main(quiz_text: str):
    qid = re.search(r"qid=([^\s|]+)", quiz_text)
    ans = re.search(r"answer=([^\s|]+)", quiz_text)
    pt  = re.search(r"point=([^\s|]+)", quiz_text)
    return {
        "qid": qid.group(1) if qid else "new",
        "answer": ans.group(1) if ans else "",
        "point": pt.group(1) if pt else ""
    }
```

- 输出声明：`qid` String、`answer` String、`point` String

---

### N7 写变量（变量赋值 Variable Assigner）

- `current_question` ← `{{命题.text}}`（覆盖）
- `current_qid` ← `{{提取题号.qid}}`（覆盖）
- `study_flow` ← 算术 `+1`
- → 回答②：`{{命题.text}}`（提示用户先作答，解析别偷看）

---

### N8 判分（LLM，answer 分支）—— 客观判卷，不许污染测量

- 模型：`deepseek-chat`，温度 0.1
- **SYSTEM**（整段贴）：

```
你是判卷机，只判客观对错，绝不评价这个人、绝不判断"他掌没掌握"、绝不改错题本。

当前这道题的完整信息：
{{current_question}}

用户刚给出的答案：
{{sys.query}}

按下面做：
1. 读题里【存档】行的 answer=<正确选项>，和用户答案比对。
2. 答对：开头写"对。"；答错：开头写"错，正确答案是X。"
3. 然后给一句为什么（基于六段解析的答案落点），公式用 LaTeX。
4. 最末尾另起一行写判定行，格式严格如下：
【判定】对   ← 或 【判定】错（二选一，别写别的）
不要输出掌握度、不建议、不打分。
```

- **USER**：留空或写"开始判卷"
- → 接 N9 推进间隔

---

### N9 推进间隔（代码节点 Code，Python）—— 1/3/7/15/30 在此发生

- 输入：`judge_text`=`{{判分.text}}`、`mistake_log`=`{{mistake_log}}`、`current_qid`=`{{current_qid}}`
- 日期不用建变量，代码里自己取当天：

```python
from datetime import date, timedelta
STAGES = [1, 3, 7, 15, 30]
def main(judge_text: str, mistake_log: list, current_qid: str):
    correct = ("【判定】对" in judge_text)
    t = date.today()
    out = []
    for m in mistake_log:
        if str(m.get("qid")) == str(current_qid):
            m = dict(m)
            cur = int(m.get("stage", 1))
            if correct:
                idx = STAGES.index(cur) if cur in STAGES else 0
                nxt = STAGES[min(idx + 1, len(STAGES) - 1)]
            else:
                nxt = 1
            m["stage"] = nxt
            m["next_date"] = (t + timedelta(days=nxt)).isoformat()
        out.append(m)
    return {"mistake_log": out, "correct": correct}
```

- 输出声明：`mistake_log` Array[Object]、`correct` Boolean

---

### N10 写错题本（变量赋值）

- `mistake_log` ← `{{推进间隔.mistake_log}}`（覆盖）
- `study_stock` ← 若 `correct` 为真则 `+1`，否则不变（用条件分支或代码节点算好再赋值）
- → 回答③：`{{判分.text}}`

> 说明：答对一道错题 → 间隔前进一格（1→3→7→15→30）；答错 → 退回第 1 天重来。这就是 1/3/7/15/30 回流。

---

### N11 归档（LLM，feedback 分支，报 Ⅰ/Ⅱ/Ⅲ 时）

- 模型：`deepseek-chat`，温度 0.2
- **SYSTEM**（整段贴）：

```
用户在 reporting 一道题的学习状态。当前题信息：
{{current_question}}

用户报的是：{{sys.query}}  （格式："题号 类型"，类型 ∈ Ⅰ蒙对 / Ⅱ空着 / Ⅲ典型错）

生成一条错题归档记录，按下面字段输出，一行一个，别加多余的话：
qid=<当前题的qid>
point=<考点>
type=<Ⅰ/Ⅱ/Ⅲ>
reason=<错因归因：对应六段解析第4段，具体到哪种误解，不许写"粗心">
hook=<变式钩子：对应六段解析第5段，怎么改条件或反着问>
```

- 输出连到 N12

---

### N12 算复习日（代码节点，Python）

- 输入：`archive_text`=`{{归档.text}}`
- 代码（解析归档文本成对象，并设首次复习 = 明天）：

```python
import re
from datetime import date, timedelta
def main(archive_text: str):
    def get(k):
        m = re.search(rf"{k}=([^\n]+)", archive_text)
        return m.group(1).strip() if m else ""
    t = date.today()
    rec = {
        "qid": get("qid"),
        "point": get("point"),
        "type": get("type"),
        "reason": get("reason"),
        "hook": get("hook"),
        "stage": 1,
        "next_date": (t + timedelta(days=1)).isoformat()
    }
    return {"record": rec}
```

- 输出声明：`record` Object

---

### N13 写错题本（变量赋值）+ 即时变式

- `mistake_log` ← **追加** `{{算复习日.record}}`
- `study_flow` ← `+1`
- → 回答④：固定话术 + 即时变式，例如："已记进错题本，明天开始第 1 天复习。要不要现在就用变式钩子做一道？"（用户说要，就走 review 分支）

> 慢反馈另一路：分类器判到"用户在评价你的出题/建议"时，不走归档，改走一个变量赋值：`feedback_pool` ← 追加 `{{sys.query}}`。攒够 3 条，命题节点的【本次出题额外指令】会自动读到并采纳。

---

### N14 筛到期错题（代码节点，review 分支）

- 输入：`mistake_log`=`{{mistake_log}}`
- 代码：

```python
from datetime import date
def main(mistake_log: list):
    t = date.today()
    due = [m for m in mistake_log
           if date.fromisoformat(m.get("next_date", "9999-12-31")) <= t]
    if not due:
        due = list(mistake_log)          # 没到期的就取最早的一条，别让复习空跑
    due.sort(key=lambda m: m.get("next_date", "9999-12-31"))
    return {"target": due[0], "due_count": len(due)}
```

- 输出声明：`target` Object、`due_count` Number
- 加条件分支：若 `mistake_log` 为空 → 直接回答"错题本还是空的，先做几道题吧"。

---

### N15 变式出题（LLM，review 分支）

- 模型：`deepseek-chat`，温度 0.5
- **SYSTEM**：

```
你是命题老师。把下面这条错题改成变式题——换数字、换问法或反着问，但考点不变，绝不是原题。

错题：{{筛到期.target}}
考纲依据：{{检索结果}}
该用户全部错题（你自己数考点集中在哪里，重点照顾）：{{mistake_log}}

要求：
1. 按六段解析出题，重点展开"识别信号、干扰项归因、变式钩子"。
2. 难度按出题引擎校准（略高于真题但别超纲），公式 LaTeX。
3. 开头注明"这是第<stage>天复习的变式"，并写出原错因让用户对照。
4. 最末尾写存档行（严格格式，别改字）：
【存档】qid=<原qid>|point=<考点>|answer=<正确选项ABCD>
```

- **USER**：`{{sys.query}}`
- → 接一个和 N6 一样的「提取题号」代码节点 → 写变量节点（`current_question` ← 变式全文，`current_qid` ← 提取的 qid，`study_flow` ← +1）→ 回答⑤：`{{变式出题.text}}`

---

### N16 面板（status 分支）

status 分支顺序：`算到期数（代码节点）→ 面板（LLM）→ 回答⑥`

先加代码节点「算到期数」，输入 `mistake_log`=`{{mistake_log}}`，输出 `due_count` Number：

```python
from datetime import date
def main(mistake_log: list):
    t = date.today()
    due = sum(1 for m in mistake_log if date.fromisoformat(m.get("next_date","9999-12-31")) <= t)
    return {"due_count": due}
```

再加面板 LLM：

- 模型：`deepseek-chat`，温度 0.2
- **SYSTEM**：

```
根据用户数据画一个 Study 面板，用 markdown，大白话，最后给一句基于趋势的建议（不要基于单日表现）。

存量 study_stock：{{study_stock}}
流量 study_flow：{{study_flow}}
错题本：{{mistake_log}}
到期未复习数：{{算到期数.due_count}}
慢反馈池：{{feedback_pool}}

面板格式：
📊 Study 面板
- 存量（知识量）: <数字> <用▓░画个10格进度条>
- 流量（今日题）: <数字>
- 错题本: <N> 题（到期待复习 <M> 题）
- 复习节奏: 列出各阶段(1/3/7/15/30)各几题
- 趋势: 一句基于近几次正确率的判断
- 一个建议: <基于趋势，不是基于今天这一把>
```

- → 回答⑥

---

## 4. 双环怎么真正转起来（验收前必读）

> ⚠️ **先说一个绕不开的现实**：上面这套用的是 Dify「会话变量」，它**关掉这个聊天窗口就清零**。而 1/3/7/15/30 是跨天、跨月的复习——你第二天打开新对话，错题本就没了，回流自然断掉。
>
> 所以这份清单的定位是：**在同一个窗口里把双环逻辑先跑通、验证对不对**（把"天"先当成"轮"来测流程）。要用真正的跨天复习，错题本得落到**外部存储**（知识库可写 / 数据库 / 在线表格），那是下一步的事，等你确认了再做，这里不擅自塞进来。

- **内环闭环**：错题本有 `next_date` → review 分支筛到期 → 出变式题 → 用户答 → N9 按对错推进 stage → 下次再到期再来一遍。答错一路退回第 1 天。
- **外环闭环**：命题/复习节点都引用了「错题考点分布」和「慢反馈池」→ 用户哪类题老错、哪类老空，下次自动优先补；慢反馈攒够 3 条才改规则（对应设计文档"快改这一次、慢改规则"）。
- **客观判分不污染测量**：判分 LLM 只输出对/错和一句理由，不输出掌握度、不评价人、不改错题本。Ⅰ/Ⅱ/Ⅲ 由用户自己报，在反馈分支记账。

---

## 5. 验收对话脚本（照着走一遍，看环转不转）

1. 说：「讲讲矩阵可逆」→ 应基于考纲讲解，公式是 LaTeX。
2. 说：「出一道矩阵可逆的题」→ 出题，且末尾有【存档】行。
3. 答：「B」→ 判对错，末尾有【判定】行；若答错，错题本没变化（因为还没报类型）。
4. 说：「刚才那题 Ⅲ」→ 错题本 +1，next_date=明天，给出即时变式提示。
5. 说：「复习」→ 筛出错题，出变式题（不是原题），注明第 1 天。
6. 把变式题答对 → 该条 stage 从 1 变 3，next_date=+3 天。
7. 说：「看看面板」→ 出现存量/流量/错题数/复习节奏/趋势建议。
8. 说：「你题太难了」→ `feedback_pool` +1；连说 3 次后再出题，难度应略微下调。

8 条都走通 → Study 双环落地，对照设计文档 5.4，这一步就算完成。

---


## 6. 三个最容易卡的点

1. **变量引用报红/拿不到值** → 敲 `/` 选，别手打 `{{}}`；知识检索的输出变量名以你界面里显示的为准（有的版本叫 `result` 或 `context`）。
2. **代码节点报错** → 输入变量类型要对：`mistake_log` 是 Array[Object]、`judge_text`/`quiz_text` 是 String；输出变量要在界面下方逐个声明类型。日期都在代码里用 `date.today()` 自己取，不用建变量。
3. **Array[Object] 追加失败** → 变量赋值器里操作选「追加（Append）」，值选节点的 Object 输出，别选成覆盖。

---

> 这份清单就一次配置，以后想改规则（比如间隔从 1/3/7/15/30 改成别的），只改 N9 里的 `STAGES` 数组和 N12 的首次天数就行。
