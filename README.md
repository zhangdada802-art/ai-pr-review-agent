# AI PR Review & Refactor Agent

一个可运行的 GitHub PR 代码评审 Agent MVP。它会在 PR 打开、更新、重新打开时：

1. 校验 GitHub Webhook 签名
2. 拉取 PR diff
3. 合并本地代码规范与仓库内 `CODE_REVIEW_GUIDELINES.md`
4. 调用 OpenAI Responses API 做结构化代码评审
5. 输出 bug、性能、安全、可维护性、测试覆盖等问题
6. 对低风险问题生成 patch / diff 建议
7. 自动回写到 GitHub PR 评论或 PR Review

> 默认不会自动提交代码到仓库。它会生成可复制的 patch。真正自动 commit 需要额外接入 GitHub Contents API 或本地 CI Runner，我建议先跑人工确认版，稳定后再打开自动提交。

---

## 目录结构

```text
ai-pr-review-agent/
  app/
    main.py              # FastAPI webhook 服务
    github_client.py     # GitHub REST API 封装
    openai_reviewer.py   # OpenAI 结构化评审 Agent
    models.py            # 结构化输出模型
    diff_utils.py        # diff 解析、过滤、分块
    report.py            # Markdown 报告生成
    security.py          # GitHub webhook 签名校验
    agent_prompts.py     # Agent 提示词
  config/
    code_rules.md        # 团队代码规范示例
  scripts/
    review_local.py      # 本地 diff 评审 CLI
    run_server.sh
  tests/
    test_diff_utils.py
  Dockerfile
  requirements.txt
  .env.example
```

---

## 快速开始

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# 编辑 .env，填入 OPENAI_API_KEY、GITHUB_TOKEN、GITHUB_WEBHOOK_SECRET

uvicorn app.main:app --host 0.0.0.0 --port 8000
```

本地调试 Webhook 可以用 ngrok：

```bash
ngrok http 8000
```

然后在 GitHub 仓库里配置 Webhook：

- Payload URL: `https://你的-ngrok域名/github/webhook`
- Content type: `application/json`
- Secret: `.env` 里的 `GITHUB_WEBHOOK_SECRET`
- Events: 选择 `Pull requests`

---

## 本地评审 diff

```bash
git diff main...HEAD > pr.diff
python scripts/review_local.py --diff pr.diff --rules config/code_rules.md --output review.md
```

---

## 环境变量

| 变量 | 说明 |
|---|---|
| `OPENAI_API_KEY` | OpenAI API Key |
| `OPENAI_MODEL` | 默认 `gpt-5.5`，也可换成你账号可用的推理/代码模型 |
| `GITHUB_TOKEN` | GitHub PAT，至少需要读取代码、写 PR 评论权限 |
| `GITHUB_WEBHOOK_SECRET` | GitHub webhook secret |
| `DRY_RUN` | `true` 时只打印，不回写 GitHub |
| `MAX_DIFF_CHARS` | 每次发送给模型的最大 diff 字符数 |
| `MAX_COMMENT_CHARS` | GitHub 评论最大长度保护 |
| `SKIP_DRAFT_PRS` | 是否跳过 draft PR |
| `POST_AS_PR_REVIEW` | `true` 时用 PR Review；默认用 issue comment |

---

## 生产化建议

- 给 Agent 增加“只评论新增行”的定位能力，减少噪音
- 将团队规范、架构设计文档、历史事故复盘接入检索
- 将安全问题单独走 Security Agent
- 对低风险 patch 先生成 suggestion，再在 CI Runner 中自动应用和跑测试
- 接入评估集：历史 PR、线上 bug、人工 review 结论，持续评估命中率和误报率
