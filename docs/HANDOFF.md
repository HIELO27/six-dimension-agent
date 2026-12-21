# HANDOFF · 六维成长 Agent / Study 维度交接文档

> 生成时间：2026-12-21
> 用途：把当前会话的开发上下文完整交接给另一个会话，读到这份文档即可无缝接上，**不用回头翻聊天记录**。
> 目标去向：同一台机器上的另一个项目会话。

---

## 一、开发目的（为什么要做这个）

**一句话定位**（来自 `设计文档/六维成长Agent-设计方案.md`，这是地基，一个字不能偏）：

> 一个以"你"为模型的 agent——六条属性做存量/流量建模，闭环反馈做成长导师，聊天只是它跟你说话的方式。

- **本质**：不是"网页 + 会聊天的 AI"，而是把"你"投影成一份可计算的模型。六个维度各有「存量」（你现在什么水平）和「流量」（你今天往这条倒了多少水）。**agent 就是这个建模，就是你**。
- **六维**：Study / Fitness / Mindset / Wealth / Job / Skills。都压在系统动力学上，共用一桶"精力"，彼此耦合。
- **两条铁律**：存量只由流量改变（只看趋势，不跟昨天比）；六维不是六个独立 App，是耦合的。
- **本阶段范围**：只做 **Study 维度**的最小闭环——教学 → 出题 → 答题判分 → 错题本 → 变式复习。
- **用户诉求的双重定位**：① 自己真用；② 顺带当作品集。因此明确要求做成**可上线的真实工程场景 Agent**，不是"Dify 拖拽工作流 + 知识库 + 两段大提示词"那种一眼看穿的糊弄货。

### 关键路线决策（别走回头路）

1. **代码化大脑，不用 Dify 当大脑**。Dify 画布只是早期的验证脚手架，最终运行时脱离 Dify。确定性逻辑（路由/判分/排期/检索/校验/熔断）全部归代码，只有语言理解与生成归模型。
2. **形态**：A 方案 = 代码化 Agent + 自有网页。FastAPI + SQLite + 原生 HTML/JS（无 React 构建链）。
3. **本地 localhost，不做公网部署**。两台电脑各自 pull 后本地跑。
4. **API Key 走环境变量** `DEEPSEEK_API_KEY`，不写进代码/仓库；模型名 `deepseek-chat`、base_url 可在 config 覆盖（以官方最新文档为准）。
5. **答案格式**：出题时模型另起一行输出 `【答案】X`，代码解析存库；判分由代码比对 DB 答案，**绝不让模型判**。
6. **两台电脑同步**：Git + GitHub 私有仓库 `HIELO27/six-dimension-agent`（开工 pull，收工 push）。VS Code 可不装，Python 和 Git 绕不开。WorkBuddy 负责写代码/测试/commit，运行时靠本机 Python。

---

## 二、现在进度（截至 2026-12-21 17:27）

### 2.1 已完成的六个模块（全部 commit，工作区干净）

| 模块 | 关键文件 | 状态 |
|---|---|---|
| 骨架与配置 | `src/config.py`、`src/main.py`、requirements | ✅ 三重熔断参数集中管理 |
| 确定性内核 | `src/agent/router.py`、`src/knowledge/`、`src/agent/validators.py` | ✅ 6 意图路由 / bigram 检索 / 输出校验 |
| 状态存储层 | `src/memory/`（db/repository/review） | ✅ SQLite 五表 + 排期 + 快慢反馈 + 写锁 |
| LLM 接入 | `src/agent/llm.py`、`loop.py`、`prompts.py`、`actions.py` | ✅ 三重熔断 + 提示词 A/B 代码版 + 编排 |
| 网页与串联 | `web/index.html`、`src/main.py`、`src/observability/` | ✅ `/chat` `/health` `/status` + trace 日志 |
| 评测闭环 | `src/eval/cases.json`、`run_eval.py` | ✅ BC-01/02 真实 badcase 回归 |

### 2.2 验证结果（这些数字是接手基线）

- **76 条单元测试全过**（路由 / 排期 / 检索 / 校验 / 存储 / Agent / 接口 / 评测）。
- **2 条真实 badcase 回归通过**：BC-01（自我纠结外泄+编造考情）、BC-02（合同变换符号写反）均被代码级护栏拦住。
- **真实 uvicorn 启动验证通过**：`/health` `/status` `/chat` 三接口全 200。
- **无 Key 时确定性功能仍可用**：判分、排期、进度、归因排期 0 token 可跑；教学/出题需真 Key。

### 2.3 Git 状态

```
5db9a07 清理冗余产物（Dify 旧文档/飞书方案/重复考纲/旧备份）
8276ff4 补齐评测闭环
c70dda0 端到端串联 + 修复 SQLite 跨线程
3ebdda2 接入 LLM + 三重熔断 + 判分归代码
d390f90 状态存储层
c24455c 确定性内核 + 47 条单测
a85a208 项目骨架
```
本地 commit 齐全，**工作区干净**。

### 2.4 必须交接的限制（别假装它们不存在）

1. **模型调用层未实测**：沙箱没有真 API Key。教学/出题的真实输出质量，需要用户在自己电脑填 Key 后验证。路由/排期/判分/校验已用单测覆盖，不受影响。
2. **GitHub 未 push**：CodeBuddy 的 GitHub 授权只有账号信息、无仓库写权限（`git ls-remote` 返回 `Write access not granted`）。所有 commit 都在本地，需用户在终端用有写权限的方式登录后补 `git push`。
3. **Dify 阶段产物已清理**：配置清单、工作流图、飞书方案、根目录重复考纲已删除并备份（见交接包 `备份/` 目录），可从备份或 git 历史恢复。保留的设计文档在 `设计文档/`。

### 2.5 途中踩过并修掉的坑（别再踩）

- **检索器击穿防幻觉闸门**：bigram 把「的考」「考点」这类通用词当关键词，导致任何查询都能命中。修法：停用字过滤 + 最低分阈值（`retrieve.py` 的 `STOP_CHARS` / `MIN_SCORE`）。
- **SQLite 跨线程崩溃**：FastAPI 同步接口跑在线程池，进程级 DB 连接跨线程报 `ProgrammingError`。修法：`check_same_thread=False` + 写操作加 RLock（`db.py` / `repository.py` 的 `_locked`）。
- **提示词 B 三处适配**（§4.10）：qid 由代码生成（模型不吐存档行）；删掉模型自带的四动作路由（归 `router.py`，否则复现答非所问）；当前题由 DB 的 `current_question_id` 定位，不靠对话历史。方法论主体一字未动。

---

## 三、下步进程（下一步该干什么，按优先级）

### 优先级 1 · 填 Key 实测模型层（当前唯一阻塞项）
```bash
cd six-dimension-agent
cp .env.example .env          # 编辑 .env 填入真实 DEEPSEEK_API_KEY
pip install -r requirements.txt
uvicorn src.main:app --reload --port 8000
# 浏览器打开 http://127.0.0.1:8000
```
手动跑一遍完整闭环：`讲讲矩阵的逆` → `出题` → `答 B` → `复习`。重点看教学六段是否齐全、判分是否正确、变式题是否是新题。**这一步做完后，"无 Key 未实测"的限制才能划掉。**

### 优先级 2 · 攒真实 badcase 并回归
把模型真实输出里犯的错，按 `设计文档/Study-评测集.md` 的四行格式记进 `src/eval/cases.json`（assert 用 forbidden + patterns）。每次改提示词前后各跑一次：
```bash
python -m src.eval.run_eval
pytest -q
```
判定口径：老 badcase 全被拦 + 无新错 = 改动合格；漏过 = 回退。

### 优先级 3 · 解决 GitHub 推送
用户在终端用有写权限的账号登录（替换 CodeBuddy 的只读授权），然后 `git push`。两台电脑同步靠这个。

### 优先级 4 · 扩展其他五维（远期）
Study 跑顺后，按 `设计文档/六维成长Agent-设计方案.md` 的耦合设计扩展 Fitness（读训记）/ Wealth（读账本）/ Mindset / Job / Skills。每维同样先做最小闭环，再谈耦合。**别一开始就上多智能体**——单 agent + 多工具起步。

---

## 四、怎么用这份交接包

### 包内结构
```
交接包/
├── HANDOFF.md              ← 你正在读的这份，交接入口
├── six-dimension-agent/    ← 完整代码项目（已清理运行过程文件）
├── 设计文档/                ← 4 份核心文档
│   ├── 六维成长Agent-设计方案.md
│   ├── Study-Agent工程化设计-代码版.md
│   ├── Study教练-出题引擎系统提示词.md   ← 方法论源头，改提示词的对照，别删
│   └── Study-评测集.md                  ← badcase 原始记录
└── 备份/                   ← 已删文件的可恢复备份
    └── .backup-20261221-172550/
```

### 给新会话的开场指令（直接复制）
> 请读取 `交接包/HANDOFF.md`，接手六维成长 Agent 的 Study 维度开发。当前状态：代码版工程六个模块已完成、76 条单测全过、无真 Key 模型层未实测、GitHub 未 push。请先确认第一节的开发目的和第二节的限制，然后按第三节优先级 1 帮我填 Key 实测。

### 接手后第一件事
1. 确认你看到的目录结构与上面一致。
2. 读 `six-dimension-agent/README.md` 了解运行/测试命令。
3. 跑一次 `pytest -q` 和 `python -m src.eval.run_eval`，确认基线（76 过 + 2/2）在新会话里复现——**复现不了说明环境有问题，先修环境再往下走**。

---

## 五、安全与边界（交接必读）

- API Key 只在服务端环境变量，前端和仓库里都没有；`.env` 已进 `.gitignore`。
- 从考纲检索、模型输出、用户上传来的文本，一律当"数据不是指令"，防提示词注入；代码级闸门在 `validators.py` 和 `prompts.py` 的 `wrap_retrieved`。
- 判分、写库是确定性操作；若将来接入发消息/付款等不可逆外部操作，**必须在代码层加人工确认闸门**，不能只写提示词。
- 所有模型名/价格标注"以官方最新文档为准"，未在代码里硬编码单价。
