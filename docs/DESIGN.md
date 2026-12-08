# Design Notes

## 1. Problem

GitHub 的新项目发现成本很高：搜索结果按 star 排序，和个人兴趣、技术栈、当前关注方向没有关系；每天手动刷又很浪费时间。gitscout 的目标是把「发现 → 判断 → 深入了解 → 反馈」做成一个常驻飞书的闭环，而不是再做一个通用聊天机器人。

## 2. Goals and non-goals

**Goals**

- 每天自动产出一份个性化 GitHub 日报，推送到飞书
- 支持围绕推荐结果的多轮追问，而不是只给链接
- 记住用户偏好，并把 👍/👎 反馈转化为画像演化
- 单进程、可私有化、可离线部署，不依赖公网回调地址
- 关键路径可回退：LLM 不可用时系统仍然可用

**Non-goals**

- 不做通用代码搜索/代码理解产品
- 不做多租户 SaaS（当前是单用户/单机器人）
- 不追求向量记忆；偏好量级小，SQLite 足够
- 不把 README 原文直接丢给用户；详情必须经过结构化提炼

## 3. Architecture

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

**Components**

| Component | Responsibility |
|---|---|
| `channels/feishu` | WebSocket lifecycle, inbound messages/card actions, outbound text/cards |
| `report/pipeline` | collect → dedup → score → render → send → record, with daily idempotency |
| `report/scorer` | LLM scoring with rubric, candidate cap, JSON retry, star fallback |
| `agent` | deepagents agent, tools, memory, profile injection |
| `memory` | SQLite recommendations/feedback/preferences; `profile.md`; LangGraph checkpointer |
| `server` | FastAPI dashboard: overview, events, recommendations, preferences, profile, scheduler |
| `scheduler` | APScheduler cron for the daily report |

## 4. Key decisions

### 4.1 Feishu long connection instead of webhook

- 长连接不需要公网域名、TLS 证书或内网穿透，适合本地/私有化部署。
- 代价：飞书按「集群推送」分发事件；同一个应用如果起多个进程，事件会被随机分到不同连接。项目用 **单实例文件锁**（`data/gitscout.lock`）保证只有一个进程连接飞书。
- 另一个坑：`lark_oapi` 1.9 的 `FeishuChannel` 会把卡片回调归一化成 `CardActionEvent`，而旧代码按 `P2CardActionTrigger` 解析，导致回调被静默丢弃；`receiver.py` 现在同时兼容两种结构。

### 4.2 Single asyncio process + SQLite

- 当前规模是单用户/单机器人，单进程 asyncio 足够，部署和调试成本最低。
- SQLite 负责推荐历史、反馈、偏好和事件日志；WAL 模式下读写并发足够。
- 代价：不能水平扩展；如果要做多租户/多机器人，需要拆分调度和存储。

### 4.3 LLM scoring with a rubric, not star sort

- 只按 star 排序会把「高 star 但无关」的项目推上来。打分器的输入是兴趣画像 + 候选仓库，输出 0~1 相关度和一段项目介绍。
- 候选上限 40 个：太多会导致输出过长、JSON 截断或空响应；同时控制 token 成本。
- 失败回退：LLM 超时/返回非法 JSON 时重试一次，仍失败则按 star 排序，并在卡片标题标注「LLM 不可用」。
- 提示词明确禁止「契合/符合/命中/适合你/关联」这类匹配判断，只写项目本身和可能的意义。

### 4.4 Structured detail cards instead of raw README

- 用户点「深入了解」时，系统先发「正在读取 README…」占位，再直接取 README（截断 8k）→ LLM 输出结构化 JSON → 渲染详情卡片。
- 四段固定结构：它是什么 / 核心能力 / 适合场景 / 注意点；底部带「适合生产吗？」「找类似项目」「打开 GitHub」。
- 好处：避免把 README 原文/大表格丢进聊天；输出长度可控，排版稳定，追问可以带上刚才的摘要作为上下文。

### 4.5 Prompt and JSON guardrails

- 打分器和详情生成都要求纯 JSON；解析前会剥离 ```json 代码块，并截取第一个 `[`/`{` 到最后一个 `]`/`}`。
- 解析失败重试一次；详情生成失败返回可渲染的兜底内容。
- 画像更新不是「从零重写」，而是增量更新；`profile._is_valid_update` 会拒绝空内容、长度大幅缩水、非 Markdown、JSON 等异常输出，保留原画像。

### 4.6 Memory layers

| Layer | Storage | Purpose |
|---|---|---|
| Conversation | LangGraph checkpointer (SQLite) | Multi-turn context per `chat_id` |
| Interest profile | `data/profile.md` | Natural-language profile fed to scorer and agent |
| Recommendations/feedback | `data/gitscout.db` | Dedup, idempotency, feedback loop |
| Preferences | `data/gitscout.db` preferences | "喜欢 Rust/用 macOS" etc., exposed as tools |

没有引入向量库：偏好量级小，SQLite LIKE 检索足够；接口已留出替换空间。

### 4.7 Reliability details

- **Daily idempotency**: `send_log` records the date; a restart won't re-send the same day.
- **Placeholder messages**: chat/detail flows send a short "正在回复…" message and delete it after the final answer, so the user gets immediate feedback without leaving noise.
- **Single-instance lock**: prevents the multi-connection event-loss problem described above.
- **Card action compatibility**: supports both `CardActionEvent` (lark_oapi 1.9+) and raw `P2CardActionTrigger`.
- **Graceful fallback**: LLM failure → star sort; detail failure → basic fallback card; send failure → log + user-facing error.

## 5. Failure modes

| Failure | Symptom | Mitigation |
|---|---|---|
| LLM timeout/invalid JSON | Empty/truncated score output | Retry once, then star fallback; card labels LLM unavailable |
| Multiple app processes | Events/card actions intermittently missing | `data/gitscout.lock` single-instance lock |
| Feishu WS reconnect/loop mismatch | Connected but no events | Dedicated WS loop + channel bg loop; raw event listener for debugging |
| README too large | Slow/expensive detail | Truncate to 8k; detail prompt asks for 250–400 chars |
| Card action shape change | Silent drop | Compatible parser for `CardActionEvent` and `P2CardActionTrigger` |
| Duplicate daily push | Same card twice | `send_log` + daily idempotency |

## 6. Evaluation & testing

- `uv run pytest -q`：87 tests，覆盖配置、GitHub client、pipeline、scorer、card、Feishu receiver/sender、memory、scheduler、observability、边界和压力场景。
- CI：GitHub Actions 在 push/PR 上跑同一套测试。
- LLM 侧：离线用真实候选 + 人工标注做小规模对比，关注相关度排序和介绍质量；线上用 star 回退作为基线。
- 手工验收：真实飞书环境跑通「自动日报 → 深入了解 → 快捷追问 → 偏好记忆 → 反馈」全链路。

## 7. Limitations & roadmap

**Current limitations**

- 单用户/单机器人；没有多租户隔离
- Feishu-only；没有 Web/CLI 入口
- SQLite 本地存储；没有向量记忆和跨设备同步
- 详情卡是点按钮触发，不是流式输出
- 没有对 GitHub API 做细粒度缓存/限流（仅靠 token 提高配额）

**Roadmap**

- 向量记忆（Chroma/Qdrant）替换 SQLite LIKE 检索
- 流式卡片（CardKit）降低等待感
- 多租户/多机器人隔离
- 更系统的离线评测集与 prompt 版本管理
- MCP GitHub server 接入（当前 REST 优先，MCP 预留）
