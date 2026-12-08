# gitscout

> 常驻飞书的 GitHub 雷达 Agent：每天生成个性化日报，支持多轮追问、偏好记忆和反馈驱动的兴趣画像。

[![中文](https://img.shields.io/badge/lang-中文-red)](README.md)
[![English](https://img.shields.io/badge/lang-English-blue)](README.en.md)

![Tests](https://img.shields.io/badge/tests-87%20passing-brightgreen)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## 1. 为什么做这个

GitHub 的项目发现很嘈杂：搜索结果按 star 排序，不看你在做什么；每天手动刷也很费时间。gitscout 把「发现 → 判断 → 深入了解 → 反馈」做成飞书里的闭环：

```
采集 → 去重 → LLM 打分 → 卡片 → 深入了解 → 多轮追问 → 记忆 → 反馈 → 画像
```

项目刻意保持小而可部署：单 Python 进程、SQLite、飞书长连接，不需要公网回调地址。

## 2. 功能

| 功能 | 说明 |
|---|---|
| 每日日报 | APScheduler 定时扫描 GitHub，LLM 排序，09:00 推送飞书交互卡片 |
| 多源采集 | 多个兴趣关键词并行搜索；单个源失败不影响其他源 |
| LLM 打分 | 结合兴趣画像给候选打分，并写两段式项目介绍 |
| 结构化详情卡 | 「深入了解」返回「是什么 / 核心能力 / 适合场景 / 注意点」，不是 README 原文 |
| 多轮追问 | 卡片按钮和自由聊天共享同一个会话线程 |
| 偏好记忆 | “我喜欢 Rust” / “记住我用 macOS” 会持久化，并在后续回答中使用 |
| 反馈闭环 | 👍/👎 累积到阈值后，增量重写兴趣画像 |
| 优雅回退 | 模型失败时自动按 star 排序，卡片标注「LLM 不可用」 |
| 幂等推送 | 每天只推一次；进程重启不重发 |
| 仪表板 | 总览、事件、推荐、偏好、画像、调度器，`http://localhost:8765` |

## 3. 架构

```mermaid
flowchart LR
    Cron[APScheduler 09:00] --> Collector[GitHub collector]
    Collector --> Dedup[Dedup against history]
    Dedup --> Scorer[LLM scorer + rubric]
    Scorer --> Card[Feishu report card]
    Card --> User[Feishu user]
    User -->|text / card action| WS[Feishu WebSocket]
    WS --> Receiver[FeishuReceiver]
    Receiver --> Agent[deepagents Agent]
    Agent --> Tools[GitHub / history / memory tools]
    Agent --> Sender[FeishuSender]
    Sender --> User
    Card --> Feedback[👍 / 👎]
    Feedback --> Profile[Interest profile]
    Profile --> Scorer
```

| 模块 | 职责 |
|---|---|
| `channels/feishu` | WebSocket 生命周期、入站消息/卡片回调、出站文本/卡片 |
| `report/pipeline` | 采集 → 去重 → 打分 → 渲染 → 发送 → 记录，按天幂等 |
| `report/scorer` | LLM 打分 + rubric + 候选上限 + JSON 重试 + star 回退 |
| `agent` | deepagents Agent、GitHub/历史/记忆工具、画像注入 |
| `memory` | SQLite 推荐/反馈/偏好、`profile.md`、LangGraph checkpointer |
| `server` | FastAPI 仪表板 |
| `scheduler` | APScheduler cron |

更完整的设计取舍见 [docs/DESIGN.md](docs/DESIGN.md)。

## 4. 设计亮点

- **飞书长连接，不需要公网 URL。** 代价是飞书按集群推送分发事件；同一个应用起多个进程时，事件会被随机分到不同连接。项目用单实例文件锁（`data/gitscout.lock`）避免这类问题。
- **LLM 打分而不是按 star 排序。** 候选上限 40 个，控制输出长度和 token 成本；JSON 解析失败重试一次，仍失败则按 star 排序并标注。
- **结构化详情卡。** 详情流程把 README 截断到 8k，要求模型输出 250–400 字的结构化 JSON，再渲染成四段卡片 + 快捷追问。
- **Prompt guardrails。** 打分和详情要求纯 JSON；解析前剥离代码块；画像更新是增量更新，并校验空内容、长度大幅缩水、非 Markdown 等异常输出。
- **记忆分层。** LangGraph checkpointer 存对话，`profile.md` 存评分画像，SQLite 存推荐/反馈/偏好。
- **可靠性。** 每日幂等、占位消息在答案后删除、兼容 `CardActionEvent`（lark_oapi 1.9+）和 `P2CardActionTrigger`、仪表板事件日志。

## 5. 快速开始

### Docker（部署推荐）

```bash
cp .env.example .env
# 填写 FEISHU_APP_ID / FEISHU_APP_SECRET / FEISHU_TARGET_CHAT_ID
# 以及 DEEPSEEK_API_KEY（或 VOLCENGINE_API_KEY）
docker compose up -d
docker compose logs -f gitscout
```

### 本地开发

```bash
git clone https://github.com/zhaijiale-git/gitscout.git
cd gitscout
uv sync
cp .env.example .env
# 编辑 .env
uv run python -m gitscout.main
```

仪表板：`http://localhost:8765`。飞书应用权限/事件配置见 [SETUP_GUIDE.md](SETUP_GUIDE.md)。

### 飞书应用要求

- 企业自建应用 + 机器人能力
- 权限：`im:message:send_as_bot`、`im:message.p2p_msg:readonly`
- 事件：`im.message.receive_v1`（长连接）
- 回调：`card.action.trigger`（长连接）
- 发布应用版本后配置才生效

## 6. 配置

所有配置通过环境变量 / `.env` 管理，完整列表见 `.env.example`。

| 变量 | 必填 | 默认值 | 说明 |
|---|---|---|---|
| `FEISHU_APP_ID` | ✅ | — | 飞书应用 App ID |
| `FEISHU_APP_SECRET` | ✅ | — | 飞书应用 App Secret |
| `FEISHU_TARGET_CHAT_ID` | ✅ | — | 日报推送目标（`ou_...` 或 `oc_...`） |
| `DEEPSEEK_API_KEY` | ✅* | — | DeepSeek API Key |
| `VOLCENGINE_API_KEY` | ✅* | — | 火山方舟 API Key（二选一） |
| `DEFAULT_PROVIDER` | ❌ | `deepseek` | `deepseek` 或 `volcengine` |
| `GITHUB_TOKEN` | ❌ | — | 提高 GitHub API 频率限制 |
| `PUSH_HOUR` / `PUSH_MINUTE` | ❌ | `9` / `0` | 每日推送时间 |
| `TOP_N` | ❌ | `5` | 每日推荐数量 |
| `CANDIDATE_MIN_STARS` | ❌ | `50` | 候选仓库最低 star 数 |
| `CANDIDATE_WINDOW_DAYS` | ❌ | `14` | 候选仓库时间窗口（天） |
| `FEISHU_ALLOWLIST` | ❌ | `[]` | 允许交互的用户 open_id 白名单 |

\* 至少需要一个 LLM Key，并与 `DEFAULT_PROVIDER` 匹配。

## 7. 项目结构

```
src/gitscout/
  config.py            # 设置 + provider 解析
  agent/model.py       # provider -> ChatOpenAI
  agent/detail.py      # 结构化详情生成
  agent/tools.py       # GitHub / 历史 / 偏好工具
  agent/runner.py      # deepagents 装配 + 画像注入
  github/client.py     # 异步 GitHub REST（搜索/README）
  report/collector.py  # 多源采集 + 单源失败隔离
  report/dedup.py      # 对历史推荐去重
  report/scorer.py     # LLM 打分 + 重试 + star 回退
  report/card.py       # 日报/详情卡片渲染
  report/pipeline.py   # 编排 + 按天幂等 + 快照
  channels/feishu/     # 接收器/发送器
  memory/store.py      # SQLite：推荐/反馈/偏好/事件
  memory/profile.py    # profile.md + 增量重写 + 校验
  scheduler.py         # APScheduler cron
  server/              # FastAPI 仪表板
  main.py              # asyncio 单进程装配
tests/                 # 单元 + 集成 + 边界 + 压力测试
web/                   # SIGNAL/NOISE 仪表板
docs/                  # 设计文档、架构说明、截图
```

## 8. 测试

```bash
uv run pytest -q
```

87 个测试覆盖配置、GitHub client、pipeline、scorer、卡片、飞书接收/发送、记忆、调度器、可观测性、边界和压力场景。CI 在 push/PR 上跑同一套测试。

## 9. 限制与路线图

**当前限制**

- 单用户/单机器人；没有多租户隔离
- 只有飞书入口；没有 Web/CLI
- SQLite 本地存储；没有向量记忆或跨设备同步
- 详情卡是点按钮触发，不是流式输出
- GitHub API 缓存/限流较少（靠 token 提高配额）

**路线图**

- 向量记忆（Chroma/Qdrant）替换 SQLite LIKE 检索
- 流式卡片（CardKit）降低等待感
- 多租户/多机器人隔离
- 更系统的离线评测集 + prompt 版本管理
- MCP GitHub server 接入（当前 REST 为主，MCP 已预留）

## 10. Demo

应用运行时，仪表板在 `http://localhost:8765`。3 分钟演示视频会在录制后补到这里。

## License

MIT，见 [LICENSE](LICENSE)。
