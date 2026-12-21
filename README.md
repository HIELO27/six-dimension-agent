# 六维成长 Agent

个人建模投影的数字分身：一个以「你」为模型的 agent——六条属性做存量/流量建模，闭环反馈做成长导师，聊天只是它跟你说话的方式。

**大脑是代码（状态机 + SQLite + 校验 + 评测），模型只负责语言理解和生成**——不是 Dify 拖拽流 + 知识库 + 两段提示词。

> 当前实现：**Study 维度**的最小闭环（教学 → 出题 → 答题判分 → 错题本 → 变式复习）。其余五维待扩展，见下方「六维蓝图与扩展约定」。

## 目录结构

```
six-dimension-agent/
├── docs/                    设计文档与交接文档
│   ├── 六维成长Agent-设计方案.md         ← 全局地基，一个字不能偏
│   ├── Study-Agent工程化设计-代码版.md   ← Study 工程方案
│   ├── Study教练-出题引擎系统提示词.md   ← 方法论源头，改提示词的对照
│   ├── Study-评测集.md                  ← badcase 原始记录
│   ├── HANDOFF.md                       ← 会话交接文档（当前进度/限制/下一步）
│   └── dimensions/                      ← 六维模块地图（每维一张占位卡）
│       ├── README.md                    ← 状态总览 + 扩展顺序 + 开工前必答三件事
│       ├── 01-study.md                  ← ✅ 已实现
│       ├── 02-mindset.md                ← 🟡 待设计
│       ├── 03-skills.md                 ← 🟡 待设计
│       ├── 04-fitness.md                ← 🟡 待设计
│       ├── 05-wealth.md                 ← 🟡 待设计
│       └── 06-job.md                    ← ⚪ 规划中（数据源未定）
├── archive/                 历史产物备份（Dify 旧文档等，可恢复）
│   └── backup-20261221-172550/
├── data/                    考纲原文 + 本地 DB（DB 不同步）
│   ├── 考纲-专业科目-清洗版.md
│   └── 考纲-公共科目-清洗版.md
├── logs/                    trace 日志（不同步）
├── src/
│   ├── agent/       路由、主循环、LLM、提示词、校验、动作
│   ├── knowledge/   考纲加载与检索
│   ├── memory/      SQLite 存储、仓储、排期
│   ├── eval/        评测集与回归脚本
│   ├── observability/ 结构化日志
│   ├── config.py    唯一读环境变量的地方
│   └── main.py      FastAPI 入口
├── tests/                   单元测试
├── web/                     原生网页（无构建链）
├── requirements.txt
├── .env.example             → 复制为 .env 填 Key（已被 gitignore）
└── README.md
```

## 六维蓝图与扩展约定

六维：**Study / Fitness / Mindset / Wealth / Job / Skills**。两条铁律：

1. **存量只由流量改变**——只看趋势，不跟昨天比。
2. **六维不是六个独立 App，是耦合的**——共用一桶「精力」，彼此影响。

当前只有 Study 跑通最小闭环。扩展时按以下约定，别走回头路：

- **逐维最小闭环**：每维先做「教学/录入 → 处理 → 判分/反馈 → 复习/复盘」的最小闭环，跑顺了再谈耦合。
- **单 agent + 多工具起步**：确定性逻辑（路由/判分/排期/检索/校验/熔断）归代码，只有语言理解与生成归模型。**别一开始就上多智能体**，调试复杂度会指数上升。
- **六维模块地图**：`docs/dimensions/` 下每维一张占位卡（状态、存量/流量、角色、数据来源、最小闭环、扩展位）。**每维开工前先更新自己的卡**，把"最小闭环"从"待设计"写成具体方案，再动代码。See `docs/dimensions/README.md`。
- **扩展位**：
  - 新维度的设计文档 → `docs/`（沿用 `<维度>-*.md` 命名）；模块状态 → `docs/dimensions/README.md`。
  - 新维度的代码 → 先在现有 `src/` 里按模块加；等第二个维度稳定、内核/维度边界清晰后，再决定是否拆 `src/dimensions/` 与 `src/core/`——**现在不拆，避免过早重构引入导入路径和回归风险**。
  - 新维度的评测 → 追加到 `src/eval/cases.json`，按维度加前缀分组（如 `mindset-`、`fitness-`）。
  - 新维度的考纲/数据 → `data/`（DB 与日志不同步）。

## 本地起步（第一次）

```bash
cd six-dimension-agent
python3.11 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # Windows: copy .env.example .env
# 编辑 .env，把 DEEPSEEK_API_KEY 换成你自己的 Key

uvicorn src.main:app --reload --port 8000
# 浏览器打开 http://127.0.0.1:8000/health
```

`.env` 和 `data/*.db`、`logs/*.jsonl` 都在 `.gitignore` 里，**不会被提交、不会同步到另一台电脑**——另一台电脑自己填自己的 Key。

## 两台电脑同步（你上班/下班切换用的流程）

代码靠 Git + GitHub 私有仓库，不靠网盘、不靠 Dify。

```bash
# 开工（到新电脑第一件事）
git pull

# 收工（离开电脑前最后一件事）
git add . && git commit -m "说明这次改了什么" && git push
```

> 代码已推送到 GitHub 私有仓库 `HIELO27/six-dimension-agent` 的 main 分支。
> 另一台电脑首次用 `git clone <仓库地址>` 拉取；之后开工 `git pull`、收工 `git add/commit/push`。
> `.env`、`data/*.db`、`logs/*.jsonl` 已被 gitignore，不会同步——每台电脑各自填 Key。

## 测试

```bash
pytest -q
python -m src.eval.run_eval
```

## 当前进度

- [x] 项目骨架、配置、FastAPI `/health`
- [x] 确定性内核（路由 / 排期 / 校验 / 检索）
- [x] 状态存储层（SQLite）
- [x] 接入 LLM、提示词、三重熔断
- [x] 网页界面与端到端串联
- [x] 评测集与可观测
- [ ] 填真 Key 实测模型层（教学/出题的真实输出质量，需用户本机验证）
- [ ] 扩展 Fitness / Wealth / Mindset / Job / Skills 五维

## 怎么验证它行不行

```bash
pytest -q                      # 76 条单测：路由/排期/检索/校验/存储/Agent/接口/评测
python -m src.eval.run_eval    # badcase 回归：BC-01/02 必须被护栏拦截
```

改提示词前后各跑一次：老 badcase 全被拦 + 无新错 = 改动合格；漏过 = 回退。
`logs/traces.jsonl` 每行是一次请求的全链路记录（路由/检索命中/token/耗时/校验结果），出问题先看它。
