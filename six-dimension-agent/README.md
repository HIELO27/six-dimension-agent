# 六维成长 Agent · Study

个人建模投影的数字分身：Study 维度的代码化工程版。
**大脑是代码（状态机 + SQLite + 校验 + 评测），模型只负责语言理解和生成**——不是 Dify 拖拽流 + 知识库 + 两段提示词。

设计依据见 `/workspace/Study-Agent工程化设计-代码版.md`；方法论资产见 `/workspace/Study教练-出题引擎系统提示词.md`。

## 目录结构

```
six-dimension-agent/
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
├── tests/           单元测试
├── web/             原生网页（无构建链）
├── requirements.txt
├── .env.example     → 复制为 .env 填 Key（已被 gitignore）
└── README.md
```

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
python src/eval/run_eval.py      # 评测阶段接入后可用
```

## 当前进度

- [x] 项目骨架、配置、FastAPI `/health`
- [x] 确定性内核（路由 / 排期 / 校验 / 检索）
- [x] 状态存储层（SQLite）
- [x] 接入 LLM、提示词、三重熔断
- [x] 网页界面与端到端串联
- [x] 评测集与可观测

## 怎么验证它行不行

```bash
pytest -q                      # 76 条单测：路由/排期/检索/校验/存储/Agent/接口/评测
python -m src.eval.run_eval    # badcase 回归：BC-01/02 必须被护栏拦截
```

改提示词前后各跑一次：老 badcase 全被拦 + 无新错 = 改动合格；漏过 = 回退。
`logs/traces.jsonl` 每行是一次请求的全链路记录（路由/检索命中/token/耗时/校验结果），出问题先看它。
