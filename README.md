# gitscout · 飞书 GitHub 雷达 Agent

每天 09:00 推 Top 5 兴趣相关 GitHub 新项目（飞书交互卡片），支持多轮闲聊 + 深入了解，靠 👍/👎 反馈越用越懂你。

> A Feishu-resident AI agent: a personalized GitHub digest every day, multi-turn follow-ups, preference memory, and feedback-driven profile evolution.

## 🎬 Demo & 作品集

- GitHub：https://github.com/zhaijiale-git/gitscout
- 3 分钟演示视频：`待补（录制后更新）`
- 仪表板：`SIGNAL/NOISE`（`http://localhost:8765`）
- 截图：`docs/screenshots/`（录制后补）
- 演示脚本：`docs/DEMO_SCRIPT.md`

## 🎯 这个项目展示了什么

- **多轮对话设计**：日报卡片 →「深入了解」→ 结构化详情卡 → 快捷追问；不是把 README 原文丢给用户
- **Prompt Engineering**：40 个候选的评分 rubric、JSON 校验与重试、详情卡结构化 JSON、画像增量更新与防御校验
- **可靠性**：LLM 失败回退 star 排序、单实例锁、飞书 WS 事件循环兼容、「正在回复…」占位与清理
- **评测**：87 个测试；真实飞书环境跑通

## ✨ 功能

- **每日 GitHub 日报**：定时采集兴趣相关新仓库，LLM 打分排序，推送飞书卡片
- **多轮对话**：飞书私聊即可就推荐项目追问、闲聊，Agent 带工具（取 README / 再搜）作答
- **偏好记忆**：用户说"我喜欢 Rust"/"记住我用 macOS"，自动记住并影响后续推荐
- **越用越懂你**：👍/👎 反馈累积后自动重写兴趣画像，影响后续打分
- **LLM 回退**：模型不可用时自动降级为 star 排序，卡片标注"LLM 不可用"
- **幂等推送**：每天只推一次，重启不重发

## 🚀 快速开始（Docker 部署，推荐）

### 1. 克隆项目

```bash
git clone https://github.com/zhaijiale-git/gitscout.git && cd gitscout
```

### 2. 填写配置

```bash
cp .env.example .env
# 编辑 .env，填写以下必填项：
#   FEISHU_APP_ID       — 飞书应用 App ID
#   FEISHU_APP_SECRET   — 飞书应用 App Secret
#   FEISHU_TARGET_CHAT_ID — 日报推送的群聊/用户 chat_id
#   DEEPSEEK_API_KEY    — DeepSeek API Key（或 VOLCENGINE_API_KEY）
```

> **所有需要填写的配置项都在 `.env` 中，注释有详细说明。**

### 3. 启动

```bash
docker compose up -d
```

### 4. 查看日志

```bash
docker compose logs -f gitscout
```

## 🛠️ 本地开发（不使用 Docker）

```bash
# 创建 conda 环境
conda create -n gitscout python=3.12 -y
conda activate gitscout

# 安装依赖
pip install -e .

# 填写配置
cp .env.example .env
# 编辑 .env...

# 跑测试
pytest tests/ -v

# 启动
python -m gitscout.main
```

## ⚙️ 配置说明

所有配置通过环境变量 / `.env` 文件管理，详见 `.env.example`：

| 变量 | 必填 | 默认值 | 说明 |
|------|------|--------|------|
| `FEISHU_APP_ID` | ✅ | — | 飞书应用 App ID |
| `FEISHU_APP_SECRET` | ✅ | — | 飞书应用 App Secret |
| `FEISHU_TARGET_CHAT_ID` | ✅ | — | 日报推送目标 |
| `DEEPSEEK_API_KEY` | ✅* | — | DeepSeek API Key |
| `VOLCENGINE_API_KEY` | ✅* | — | 火山方舟 API Key（二选一） |
| `DEFAULT_PROVIDER` | ❌ | `deepseek` | 模型提供方：`deepseek` 或 `volcengine` |
| `GITHUB_TOKEN` | ❌ | — | GitHub Token，提高 API 频率限制 |
| `PUSH_HOUR` | ❌ | `9` | 每日推送时间（时） |
| `PUSH_MINUTE` | ❌ | `0` | 每日推送时间（分） |
| `TOP_N` | ❌ | `5` | 每日推荐数量 |
| `CANDIDATE_MIN_STARS` | ❌ | `50` | 候选仓库最低 star 数 |
| `CANDIDATE_WINDOW_DAYS` | ❌ | `14` | 候选仓库时间窗口（天） |
| `FEISHU_ALLOWLIST` | ❌ | `[]` | 允许交互的用户白名单 |

> *必填项：至少需要 `DEEPSEEK_API_KEY` 或 `VOLCENGINE_API_KEY` 之一，与 `DEFAULT_PROVIDER` 匹配。

## 🏗️ 架构

```
                  ┌───────────────────────────────────────┐
                  │   常驻守护进程 (asyncio, 单进程)         │
                  │                                         │
 每天09:00 ──────▶│  Scheduler ─▶ report/pipeline           │
                  │     collector → dedup → scorer → card   │
                  │                  │                      │
  飞书 WS 长连接 ◀┤  channels/feishu (lark_oapi)            │
  (lark_oapi WS) │   receiver: 文本消息 / 按钮事件          │
                  │   sender:   推卡片 / 发回复              │
                  │                  │                      │
                  │  agent/brain (deepagents + LLM)         │
                  │   tools: GitHub / 推荐历史 / 偏好记忆    │
                  │   middleware: memory/skills/summarize…  │
                  │                  │                      │
                  │  memory: preferences(SQLite) + profile  │
                  └───────────────────────────────────────┘
```

## 📁 项目结构

```
src/gitscout/
  config.py            # 设置 + provider 解析
  agent/model.py       # provider → ChatOpenAI
  agent/tools.py       # GitHub / 推荐历史 / 偏好记忆 → LangChain 工具
  agent/runner.py      # 装配 create_deep_agent + 画像注入 + 重建
  github/client.py     # httpx GitHub REST (search/readme)
  report/collector.py  # 多源采集 + 单源失败隔离
  report/dedup.py      # 对历史去重
  report/scorer.py     # 打分排序 + LLM 失败回退 star
  report/card.py       # 飞书日报卡片渲染
  report/pipeline.py   # 编排 + 当天幂等
  channels/feishu/
    receiver.py        # channel 生命周期 + 入站分发
    sender.py          # 出站发送 (复用 channel)
  memory/store.py      # SQLite: 推荐/反馈/偏好/发送日志
  memory/profile.py    # 画像 md 读写 + LLM 重写
  scheduler.py         # APScheduler 每日 cron
  feedback.py          # 按钮 → 写反馈 → 阈值触发重写
  main.py              # asyncio 单进程装配
data/                  # 运行时 (.gitignore): gitscout.db / profile.md / checkpoints.db
tests/                 # 单元 + 集成 + 压力 + 边界 + 冒烟测试
```

## 🧠 记忆系统

三层记忆设计，v1 本地存储，后续可平滑迁移向量库（类 mem0）：

| 层 | 存储 | 用途 | 迁移路径 |
|----|------|------|----------|
| 对话历史 | LangGraph checkpointer (SQLite) | 多轮对话上下文 | — |
| 兴趣画像 | `data/profile.md` | LLM 可读的自然语言画像，喂给打分器+对话 | — |
| 推荐历史+反馈 | `data/gitscout.db` | 去重 + 幂等 + 反馈闭环 | — |
| **用户偏好** | `data/gitscout.db` preferences 表 | "喜欢 Rust"/"用 macOS" 等个人偏好 | → 向量库 (mem0) |

偏好通过三个 LangChain 工具暴露给 Agent：
- `remember_preference(content, kind)` — 记住偏好
- `recall_preferences(query, limit)` — 检索偏好
- `forget_preference(pref_id)` — 忘掉偏好

## 🔄 切换 Provider

`.env` 改 `DEFAULT_PROVIDER`：
- `deepseek` — api.deepseek.com（推荐，通用对话能力强）
- `volcengine` — 火山方舟 Coding Plan（编程套餐，注意配额）

都走 OpenAI 兼容，改配置即切换。

## 🧪 测试

```bash
# 全量测试
pytest tests/ -v

# 只跑单元测试
pytest tests/ -v --ignore=tests/test_stress.py

# 只跑压力测试
pytest tests/test_stress.py -v

# 只跑冒烟测试
pytest tests/test_smoke.py -v
```

## 📦 后续扩展（已留架子）

- **Skills**：在 `skills/<name>/SKILL.md` 创建，`main.py` 中设 `skills_paths=["/skills/"]`
- **MCP**：通过 `langchain-mcp-adapters` 把 MCP server 工具合并进 `create_deep_agent(tools=...)`，在 `.env` 配 `GITHUB_MCP_URL` / `GITHUB_MCP_TOKEN`
- **向量记忆**：`Store.search_preferences` 目前用 LIKE 模糊检索，后续可接入 embedding + 向量库（如 Chroma/Qdrant），只改 `memory/store.py` 的检索方法，上层代码不用动

## 📄 License

MIT
