# gitscout · 飞书 GitHub 雷达 Agent

> 常驻飞书的 AI Agent，每天推送个性化 GitHub 新项目，越用越懂你。

---

## 一、项目做什么

gitscout 是一个**常驻飞书机器人**，核心做三件事：

1. **每日 GitHub 日报**：每天 09:00（可配）自动采集与用户兴趣相关的 GitHub 新仓库，经 LLM 打分排序后推送 Top N（默认 5 个）交互卡片到飞书群。
2. **多轮对话 + 深入了解**：用户在飞书私聊机器人即可闲聊、追问项目细节，Agent 能调 GitHub 工具取 README / 再搜索，带上下文回复。
3. **偏好记忆 + 画像演化**：用户点 👍/👎 按钮、或对话中说"我喜欢 Rust"，系统自动记忆并更新兴趣画像，后续推荐越来越精准。

---

## 二、功能清单

| 功能 | 说明 |
|------|------|
| 定时日报推送 | APScheduler 触发，cron 可配（默认 09:00） |
| 多源采集 | 按种子关键词搜 GitHub，单源失败隔离不影响其他源 |
| LLM 打分排序 | 画像 + 候选仓库喂 LLM，输出 0~1 相关度分 + 一句话理由 |
| LLM 回退 | 模型不可用时自动降级为 star 排序，卡片标注"LLM 不可用" |
| 飞书交互卡片 | 每个仓库带 👍/👎/深入了解 三个按钮 |
| 幂等推送 | 当天只推一次，重启不重发 |
| 多轮闲聊 | 飞书私聊文本 → deepagents Agent → 飞书线程内回复 |
| 深入了解 | 点按钮 → Agent 自动取 README 并详细介绍 |
| 👍/👎 反馈 | 累积到阈值后自动 LLM 重写兴趣画像 |
| 偏好记忆 | "喜欢 Rust"/"记住我用 macOS" → 持久化 → 影响后续对话和推荐 |
| 对话历史持久化 | LangGraph checkpointer (SQLite)，按 chat_id 独立线程 |
| Provider 可切换 | DeepSeek / 火山方舟，改配置即切换，均走 OpenAI 兼容 |
| MCP 预留 | 配置项已留位，后续通过 langchain-mcp-adapters 接入 |
| Skills 预留 | skills 目录已建，后续加 SKILL.md 即可扩展 |
| Docker 部署 | 一键 `docker compose up -d`，所有配置走 .env |

---

## 三、技术架构

```
                  ┌───────────────────────────────────────┐
                  │   常驻守护进程 (asyncio 单进程)          │
                  │                                         │
 每天09:00 ──────▶│  APScheduler ─▶ report/pipeline         │
                  │     collector → dedup → scorer → card   │
                  │                  │                      │
  飞书 WS 长连接 ◀┤  channels/feishu (lark_oapi)            │
  (lark_oapi WS) │   receiver: 文本消息 / 按钮事件          │
                  │   sender:   推卡片 / 发回复              │
                  │                  │                      │
                  │  agent/brain (deepagents + LLM)         │
                  │   tools: GitHub / 历史 / 偏好记忆        │
                  │   middleware: memory/skills/summarize   │
                  │                  │                      │
                  │  memory: SQLite + profile.md + checkpt  │
                  └───────────────────────────────────────┘
```

### 核心技术栈

| 组件 | 技术 | 为什么选它 |
|------|------|-----------|
| Agent 框架 | **deepagents** (LangGraph 上层封装) | 内置 skills/memory/subagents/summarization 中间件，开箱即用 |
| 飞书连接 | **lark_oapi** (FeishuChannel) | 官方 SDK，WS 长连接收发一体，验证过稳定 |
| 定时调度 | **APScheduler** (AsyncIOScheduler) | 轻量 cron，与 asyncio 天然配合 |
| LLM | **ChatOpenAI** (langchain-openai) | OpenAI 兼容协议，统一接入 DeepSeek/火山方舟 |
| 对话持久化 | **LangGraph checkpointer** (SQLite) | 按 thread_id 存对话，Agent 天然支持 |
| GitHub API | **httpx** (AsyncClient) | 异步 HTTP，MockTransport 方便测试 |
| 配置管理 | **pydantic-settings** | 从 .env 自动加载，类型校验 |
| 数据存储 | **sqlite3** (标准库) | 零依赖，推荐历史/反馈/偏好/发送日志 |

### 数据流

1. **日报流**：cron → 按关键词搜 GitHub → 去重(对历史) → LLM 打分 → Top N → 渲染卡片 → 推送飞书 → 记录历史
2. **反馈流**：点 👍/👎 → 写 feedback 表 → 累积到阈值 → LLM 重写画像 md → Agent rebuild
3. **对话流**：用户消息 → deepagents Agent (画像 + 历史 + 工具) → 飞书回复
4. **记忆流**：用户说偏好 → remember_preference 工具 → SQLite preferences 表 → recall/recall 影响 Agent 回答

---

## 四、记忆系统设计

三层记忆，本地存储，后续可平滑迁移向量库：

| 层 | 存储 | 内容 | 检索方式 | 迁移路径 |
|----|------|------|----------|----------|
| 对话历史 | `checkpoints.db` (LangGraph) | 完整对话消息序列 | 按 thread_id 读取 | — |
| 兴趣画像 | `profile.md` (文件) | 自然语言画像：关注领域/喜欢特征/不感兴趣 | 全文读入 system prompt | — |
| 推荐历史+反馈 | `gitscout.db` recommendations/feedback | 已推仓库、分数、👍/👎 | SQL 查询 | — |
| **用户偏好** | `gitscout.db` preferences | "喜欢 Rust"/"用 macOS" 等 | **SQLite LIKE 模糊匹配** | → 向量库 (mem0/Chroma) |

### 偏好记忆的当前实现

**没有向量数据库，没有 embedding 模型**。当前实现是：

- 存储：SQLite `preferences` 表，字段 `user_id / kind / content / meta`
- 检索：`Store.search_preferences(query="Rust")` → `WHERE content LIKE '%Rust%'` 关键词模糊匹配
- 暴露给 Agent 的 3 个 LangChain 工具：
  - `remember_preference(content, kind)` — 记住
  - `recall_preferences(query, limit)` — 检索
  - `forget_preference(pref_id)` — 忘记
- **迁移路径**：将来接向量库时，只需替换 `Store.search_preferences` 方法的实现（换成 embedding + cosine similarity），上层 Agent 工具代码完全不动

这种方案是**务实的 v1 折中**：用户偏好量级小（几十到几百条），LIKE 模糊匹配够用；等量级上来或需要语义检索时再接向量库，接口已预留。

---

## 五、部署方式

### Docker（推荐生产部署）

```bash
cp .env.example .env   # 填写飞书凭证 + LLM API Key
docker compose up -d    # 启动
docker compose logs -f  # 看日志
```

### 本地开发

```bash
conda activate cat_dev
pip install -e .
cp .env.example .env   # 填写配置
python -m gitscout.main
```

---

## 六、后续扩展方向

- **向量记忆**：偏好检索从 LIKE 升级为 embedding + 向量库
- **MCP 接入**：通过 langchain-mcp-adapters 接入 GitHub MCP server
- **Skills 扩展**：在 skills/ 目录加 SKILL.md
- **多用户**：当前单用户，后续可按 user_id 隔离
- **Web 管理**：当前纯飞书交互，后续可加管理界面
