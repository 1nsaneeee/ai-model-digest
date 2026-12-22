# ai-model-digest

为 Personal Agent（如 Dot、Gemini Agent 等）准备的 **AI 模型生命周期晨报订阅服务**。

每天定时追踪各大平台的模型**新增、下架、弃用预告（Deprecation）、价格与上下文窗口变更**，生成**人机双读**（顶部精简摘要 + 底部严格 Schema JSON 块）的晨报邮件，通过 Gmail SMTP 投递至指定邮箱，供 Personal Agent 像读报纸一样自动获取最新模型动态。

---

## 核心特性

- **零服务器运行**：基于 GitHub Actions 定时运行（默认每天北京时间 `06:00`），快照直接落盘在仓库 `snapshots/` 中，免费额度绰绰有余。
- **配置驱动、易扩展**：所有数据源集中在 `config/sources.yaml`，改配置即可增删或启停平台，无需修改代码。
- **分层采集与精准 Diff**：
  - **结构化清单快照 Diff**：原生支持 [OpenRouter](https://openrouter.ai/api/v1/models) 与 [models.dev](https://models.dev/api.json)（覆盖 OpenCode / OpenAI / Anthropic / Google / DeepSeek 等），精确捕获 `removed`、`deprecated`、`added`、`price_changed`、`context_changed`，过滤微小浮点噪点与描述微调。
  - **官方动态源**：原生支持 GitHub Releases（内置 `anomalyco/opencode`）与通用 RSS/Atom（内置 OpenAI Official Release Notes，预留 X / RSSHub 桥接位）。
- **面向 Agent 的人机双读协议**：
  - 固定标题格式 `[ModelDigest] YYYY-MM-DD | Breaking:X Added:Y Changed:Z`，便于邮箱规则自动归档至专属 Label。
  - 邮件正文同时提供纯文本（`text/plain`）与简洁 HTML（`text/html`），底部内嵌严格 `schema_version: "1.0"` JSON 块，兼容仅读纯文本的 Agent。
- **防间接提示词注入（Prompt Injection）**：
  - 非结构化公告（RSS / Releases / 社媒）由无工具权限的免费 LLM 清洗（默认 OpenRouter `openrouter/free`，支持一键切换 Google AI Studio 等 OpenAI 兼容接口），且强制经白名单校验、长度截断与 URL 协议检查，**绝不原样透传外部正文**。
  - 免费接口限流或未配置 Key 时自动降级为 `verified: false` 的净化短标题提醒，并列出异常来源，不中断主链路。
- **可靠事务与冷启动保护**：
  - 首次运行仅建基线并发一封初始化确认信，不刷屏；
  - 无变更且无异常时默认静默（不发空邮件，同时推进已读条目快照避免重复清洗）；
  - 需要发信时仅在 SMTP 发送成功后更新成功源快照，单源报错不牵连其余信源，发信失败不改快照。

---

## 工作流程

```text
config/sources.yaml
        │
        ▼  GitHub Actions (每日 06:00 UTC+8 / 支持手动触发)
  多源采集 (OpenRouter / models.dev / GitHub Releases / RSS / 可选 X)
        │
        ├── 清单源 ──► 与 snapshots/ 做精确生命周期 Diff
        └── 动态源 ──► 去重 (seen_ids) ──► 免费 LLM 清洗 + 白名单净化
        │
        ▼
  渲染「人机双读」邮件 (Breaking > Added > Changed + 底部 JSON 块)
        │
        ▼
  Gmail SMTP 投递 ──► 收件箱自动打 AI-Model-Digest 标签 ──► Personal Agent 读取
```

---

## 快速开始（本地试跑）

需要 **Python 3.12+**，运行时仅依赖 `httpx` 和 `PyYAML`。

```bash
git clone https://github.com/1nsaneeee/ai-model-digest.git
cd ai-model-digest

python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

python -m pip install -e ".[dev]"
pytest -v

# 真实公网试跑（不发邮件、不写入 snapshots/）
python -m ai_model_digest.cli --dry-run
```

常用 CLI 参数：
- `--config PATH`：指定配置文件路径（默认 `config/sources.yaml`）
- `--snapshots-dir PATH`：指定快照目录（默认 `snapshots`）
- `--dry-run`：仅拉取、计算并打印邮件预览，不发信、不写快照
- `--force-send`：即使无变更也强制发信，用于验证 SMTP 连通性

---

## 部署到 GitHub Actions

1. Fork 或推送到你的 GitHub 仓库。
2. 在仓库 `Settings → Secrets and variables → Actions` 中添加以下 Secrets：

| Secret 名称 | 必填 | 说明 |
|---|---|---|
| `GMAIL_ADDRESS` | 是 | 发件 Gmail 邮箱地址 |
| `GMAIL_APP_PASSWORD` | 是 | Gmail 应用专用密码（去空格，见 [配置文档](docs/agent-setup.md)） |
| `RECIPIENT_EMAIL` | 是 | 收件邮箱地址（建议专用子邮箱或 `+alias`） |
| `LLM_API_KEY` | 推荐 | 免费清洗 LLM Key（默认对应 OpenRouter，不配则自动降级为短标题提醒） |
| `LLM_BASE_URL` | 否 | 默认 `https://openrouter.ai/api/v1`；切换 Google AI Studio 可填 `https://generativelanguage.googleapis.com/v1beta/openai` |
| `LLM_MODEL` | 否 | 默认 `openrouter/free`；切换 Google AI Studio 可填账号可用的免费 Flash 模型 |

> `GITHUB_TOKEN` 由 GitHub Actions 自动提供，用于拉取 GitHub Releases 与回写 `snapshots/`。

3. 在仓库 `Actions → Daily model digest → Run workflow` 手动触发一次（`dry_run=false`）：
   - 首次运行会收到 `[ModelDigest] 初始化完成` 确认信，并自动向 `snapshots/` 提交基线快照；
   - 之后每天北京时间 `06:00`（`cron: '0 22 * * *'`）自动执行。

---

## 配置信源与接入 Personal Agent

- **增删信源**：直接编辑 `config/sources.yaml`（支持 `openrouter_models`、`models_dev`、`github_releases`、`rss_feed` 四种类型；X 账号可通过 RSSHub 或任意 RSS 桥接地址接入）。
- **Gmail 过滤规则与 Agent 读取指令**：详见 [docs/agent-setup.md](docs/agent-setup.md)。

---

## License

本项目采用 [MITNC-1.0](LICENSE)（`LicenseRef-MITNC-1.0`）许可。
