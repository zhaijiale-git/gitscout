# SIGNAL/NOISE · 演示脚本（4 分钟）

> 目标：让对方在 4 分钟内看到「自动日报 → 深入了解 → 多轮追问 → 记忆 → 反馈闭环」，并感受到产品审美和 Prompt Engineering。

---

## 0. 录制前检查清单

### 0.1 停掉旧进程

只允许一个 gitscout 实例（飞书长连接是集群推送，多进程会互相抢事件）。

```powershell
Get-CimInstance Win32_Process -Filter "name='python.exe'" |
  Where-Object { $_.CommandLine -like '*gitscout.main*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```

### 0.2 一键重置

```powershell
.venv\Scripts\python.exe scripts\demo_reset.py --minutes 3
```

脚本会：

- 备份并清空 `data/gitscout.db`、`checkpoints.db`、`last_report.json`、`profile.md`
- 把 `PUSH_HOUR/PUSH_MINUTE` 设到 3 分钟后
- 保留 `data/memory/AGENTS.md`（想彻底清空记忆就加 `--reset-memory`）

### 0.3 启动并确认

```powershell
.venv\Scripts\python.exe -m gitscout.main
```

打开 `http://localhost:8765`：

- 状态栏「在线」
- 调度器页显示「下次执行」= 刚才设的时间

### 0.4 飞书

- 删除和机器人 `leo` 的聊天记录（不要删机器人/应用）
- 关闭飞书通知、微信/邮件通知
- 录屏 1080p / 30fps，深色主题，浏览器只留 dashboard

> 彩排一次后，重新跑 `demo_reset.py --minutes 3` + 删除聊天记录，再正式录。

---

## 1. 分镜与旁白

| 时间 | 画面 | 操作 | 中文旁白 | English subtitle suggestion |
|---|---|---|---|---|
| 0:00–0:15 | Dashboard 调度器页 + 飞书聊天 | 展示「下次执行」时间 | “这是一个常驻飞书的 GitHub 雷达 Agent。每天自动筛 5 个值得看的新项目，今天我把推送时间调到了现在。” | A Feishu-resident GitHub radar agent. Every day it picks five new projects worth reading — I've moved today's push to now. |
| 0:15–0:45 | 飞书聊天 | 等卡片自动到达；打开卡片 | “卡片到了。它不是按 star 简单排序：LLM 会结合我的兴趣画像打分，并为每个项目写两段介绍。” | Here it is. Not a star-sorted list — an LLM scores each repo against my profile and writes a two-paragraph brief. |
| 0:45–1:15 | 日报卡片 | 滚动 5 个项目；指出两段式介绍和按钮 | “第一段讲项目是什么，第二段讲它可能的意义和场景。每个项目都有用/不感兴趣/深入了解。” | Paragraph one: what it is. Paragraph two: why it matters. Every item has three actions. |
| 1:15–1:50 | 日报卡片 | 点「深入了解」 | “点深入了解。它不会把 README 原文贴给我，而是先给即时反馈，再生成结构化详情卡。” | Deep dive doesn't dump the README. It acknowledges immediately, then builds a structured brief. |
| 1:50–2:10 | 详情卡片 | 展示四段：它是什么/核心能力/适合场景/注意点 | “四段：它是什么、核心能力、适合场景、注意点。下面还有快捷追问。” | What it is, core capabilities, scenarios, caveats — plus follow-up shortcuts. |
| 2:10–2:35 | 详情卡片 → 聊天 | 点「适合生产吗？」；再追问「和 blender-mcp 比呢？」 | “点『适合生产吗』进入多轮对话；它带着刚才的摘要回答。我还可以继续追问对比。” | The quick question starts a multi-turn thread with the brief as context. I can keep asking comparisons. |
| 2:35–3:00 | 聊天 + Dashboard 偏好页 | 输入「我喜欢 Rust 和 MCP 生态」；打开偏好记忆页 | “我告诉它我喜欢 Rust 和 MCP 生态。它会记住，并在后续推荐和回答里使用。” | I tell it I like Rust and the MCP ecosystem. It remembers and uses that later. |
| 3:00–3:20 | 日报卡片 + Dashboard 反馈页 | 点 👍/👎；展示「已记录」 | “点 👍/👎，反馈写进数据库；累计到阈值后，它会重写兴趣画像，下一次推荐会变。” | Feedback is stored; after enough signals it rewrites the interest profile and changes future picks. |
| 3:20–3:40 | Dashboard 总览/事件/推荐 | 切几个页签 | “仪表板能看到调度、事件、推荐历史、偏好和画像。架构是飞书长连接 + deepagents + SQLite 记忆。” | The dashboard exposes scheduling, events, history, preferences and the evolving profile. |
| 3:40–3:50 | 聊天 | 输入「发一下新的日报」 | “也可以直接在聊天里说『发一下新的日报』，它会重发卡片，而不是生成一段长文。” | You can also ask for the daily report in chat — it resends the card, not a wall of text. |
| 3:50–4:00 | GitHub/README | 收尾 | “核心不是接了一个模型，而是把推荐、追问、记忆、反馈做成了闭环。代码和设计文档在 GitHub。” | The point isn't the model — it's the loop: recommend, discuss, remember, improve. |

---

## 2. 录制设置

- 分辨率 1080p，30fps；OBS 或 Windows Game Bar
- 深色主题；飞书窗口放大到 125%–150%
- 关闭通知、隐藏 `.env`、不要出现 API Key/手机号
- 旁白可以后期录；先录屏再配音更稳
- 海外团队：加英文字幕；README 至少放一段英文摘要

---

## 3. 录完收尾

```powershell
# 恢复每天 09:00
.venv\Scripts\python.exe scripts\demo_reset.py --restore
```

- 停掉 gitscout 进程
- 轮换飞书 App Secret 和 DeepSeek API Key（已经在聊天里出现过）
- 把视频、GitHub、1 页设计说明一起发给对方

---

## 4. 常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 点按钮没反应 | 又有多个 gitscout 进程在跑 | 全部停掉，只留一个；单实例锁会拦住第二个 |
| 日报没按时间推 | `.env` 改完没重启应用 | 重启 `python -m gitscout.main` |
| 日报没推 | 当天已经发过（幂等） | 跑 `demo_reset.py --minutes 3` 重置 |
| 详情卡很久 | README 较大 + LLM 生成 | 正常 5–15 秒；先有「正在读取 README…」占位 |
| 聊天没回复 | 消息发到了别的会话 | 确认聊天窗口是 `leo`，输入框显示「发送给 leo」 |
