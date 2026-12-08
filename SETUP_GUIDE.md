# gitscout 环境变量获取指南

> **目标**：拿到所有必需的 API Key 和配置值，让 gitscout（飞书 GitHub 雷达）真正跑起来。

---

## 你需要的全部东西（一览）

| # | 变量 | 用途 | 必填 | 获取耗时 |
|---|------|------|------|---------|
| 1 | `FEISHU_APP_ID` | 飞书应用标识 | ✅ | ~15 分钟 |
| 2 | `FEISHU_APP_SECRET` | 飞书应用密钥 | ✅ | 同上 |
| 3 | `FEISHU_TARGET_CHAT_ID` | 日报推送目标 | ✅ | ~2 分钟 |
| 4 | `FEISHU_ALLOWLIST` | 可交互用户白名单 | ❌ | ~1 分钟 |
| 5 | `DEEPSEEK_API_KEY` (或火山) | LLM 调用 | ✅ 选一个 | ~5 分钟 |
| 6 | `GITHUB_TOKEN` | GitHub 搜索 | 强烈建议 | ~3 分钟 |

---

## 1. 飞书应用 (App ID + App Secret + 权限)

这是整个系统的"骨架"——没有它，什么都跑不起来。

### 1.1 创建飞书应用

1. 浏览器打开 **[飞书开放平台](https://open.feishu.cn/app)**
2. 用你的飞书账号登录（推荐用**管理员账号**，省去后续审核麻烦）
3. 点击右上角 **「创建企业自建应用」**（不是"应用商店应用"）
4. 填写：
   - **应用名称**：随意，如 `GitHub雷达`
   - **应用描述**：随意，如 `每日推送GitHub新项目`
5. 点击「确定创建」

### 1.2 拿到 App ID 和 App Secret

1. 进入应用后，左侧菜单点 **「凭证与基础信息」**
2. 在「应用凭证」区域，你会看到：
   - **App ID**（形如 `cli_xxxxxxxxxxxx`）
   - **App Secret**（点击眼睛图标可见，形如 `xxxxxx...`）
3. 👉 **把这两个值记下来**，对应 `.env` 中的：
   ```
   FEISHU_APP_ID=cli_xxx
   FEISHU_APP_SECRET=xxx
   ```

### 1.3 添加机器人能力

1. 左侧菜单 → **「应用能力」**
2. 点击「添加应用能力」→ 选择 **「机器人」**
3. 确认添加

### 1.4 配置权限（⚠️ 最容易漏掉的步骤）

1. 左侧菜单 → **「权限管理」**
2. 在搜索框逐个搜索并**开通**以下权限（搜到后点"开通"按钮）：

| 权限标识 | 中文名 | 用途 |
|---------|-------|------|
| `im:message` | 获取与发送消息 | 基础权限 |
| `im:message:send_as_bot` | 以机器人的身份发消息 | 发日报和回复 |
| `im:message.p2p_msg:readonly` | 读取单聊消息 | 接收你和机器人的私聊 |
| `im:message:receive_as_bot` | 接收机器人消息 | 接收事件推送 |

> 💡 快捷方法：在"权限管理"页面点 **「批量导入」**，粘贴以下 JSON：
> ```json
> {"scopes": {"tenant": ["im:message","im:message:send_as_bot","im:message.p2p_msg:readonly","im:message:receive_as_bot"]}}
> ```

### 1.5 配置事件订阅（接收消息）

1. 左侧菜单 → **「开发配置」→「事件与回调」**
2. **订阅方式**：选择 **「使用长连接接收事件」**（不需要公网 URL！）
3. 点击「添加事件」→ 搜索 **`im.message.receive_v1`** → 勾选添加
4. 点击「保存」

### 1.6 发布应用（⚠️ 配置完不发布不生效！）

1. 左侧菜单 → **「版本管理与发布」**
2. 点击 **「创建版本」**→ 填写版本号 `1.0.0` → 保存
3. 点击 **「申请发布」**
4. 如果是管理员账号，可以自己审批通过；否则等管理员在飞书管理后台审批

---

## 2. 日报推送目标 (FEISHU_TARGET_CHAT_ID)

日报需要知道**推送到哪里**。你有两个选择：

### 选项A：推送到你和机器人的私聊（推荐先这样）

1. 在飞书里搜索你刚创建的应用名（就是 1.1 里取的名）
2. 进入和机器人的对话，**随便发一条消息**（如"你好"）
3. 获取你的 **open_id**：
   - **方法一**：启动 gitscout 后看日志，发给机器人的消息在日志中会显示 `sender_id`，这就是你的 open_id
   - **方法二**：在飞书开放平台 → 「应用功能」→「机器人」→ 事件列表中可以找到最近交互的用户 open_id
4. open_id 形如 `ou_xxxxxxxxxxxxx`，填入 `.env`：
   ```
   FEISHU_TARGET_CHAT_ID=ou_xxxxx
   ```

### 选项B：推送到群聊

1. 在飞书创建一个群，把机器人拉进群
2. 获取群的 chat_id：
   - 在飞书开放平台 → 「应用功能」→「机器人」→ 事件列表中，看机器人收到的群消息事件，其中包含 `chat_id`
   - chat_id 形如 `oc_xxxxxxxxxxxxx`
3. 填入 `.env`：
   ```
   FEISHU_TARGET_CHAT_ID=oc_xxxxx
   ```

---

## 3. LLM API Key（选一个）

gitscout 需要 LLM 来做推荐打分、对话、画像演化。**DeepSeek 和火山方舟二选一即可**。

### 选项A：DeepSeek（推荐，便宜好用）

1. 浏览器打开 **[platform.deepseek.com](https://platform.deepseek.com)**
2. 注册账号（用邮箱即可）→ 登录
3. 左侧菜单点 **「API Keys」**
4. 点击 **「创建新的 API Key」**，起个名字（如 `gitscout`）
5. 🔴 **立刻复制**！关闭弹窗后 Key 不会再显示
6. Key 形如 `sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`
7. 去 **「Billing」** 页面充值少量余额（新用户通常送 10 元额度，够用一阵子）
8. 填入 `.env`：
   ```
   DEFAULT_PROVIDER=deepseek
   DEEPSEEK_API_KEY=sk-xxxxx
   ```
   其他 DeepSeek 字段用默认值即可。

### 选项B：火山方舟（字节跳动/豆包模型）

1. 浏览器打开 **[console.volcengine.com/ark](https://console.volcengine.com/ark/)**
2. 注册火山引擎账号 → 完成**实名认证**（个人需上传身份证）
3. 左侧菜单 → **「API Key 管理」**
4. 点击 **「创建 API Key」** → 命名 → **复制保存**
5. 左侧菜单 → **「在线推理」** → 创建推理接入点（或直接用模型名 `doubao-seed-2.0-code`）
6. 填入 `.env`：
   ```
   DEFAULT_PROVIDER=volcengine
   VOLCENGINE_API_KEY=你的APIKey
   VOLCENGINE_BASE_URL=https://ark.cn-beijing.volces.com/api/coding/v3
   VOLCENGINE_MODEL=doubao-seed-2.0-code
   ```
   > ⚠️ 注意：默认 base_url 是 **Coding Plan 专用**端点。如果你是普通方舟用户，改为 `https://ark.cn-beijing.volces.com/api/v3`。

---

## 4. GitHub Token（强烈建议）

不加 Token 也能用，但 GitHub 未认证 API **每小时只能 60 次**请求，日报的候选采集很容易撞墙。

### 获取步骤

1. 登录 GitHub → 右上角头像 → **Settings**
2. 左侧菜单最下面 → **Developer settings** → **Personal access tokens** → **Tokens (classic)**
3. 点击 **「Generate new token (classic)」**
4. 填写：
   - **Note**：`gitscout`
   - **Expiration**：选一个过期时间（建议 90 天或更长）
   - **勾选 scope**：只需要 `public_repo`（搜索公开仓库和读 README）
5. 点击底部 **「Generate token」**
6. 🔴 **立刻复制** `ghp_xxxx...`
7. 填入 `.env`：
   ```
   GITHUB_TOKEN=ghp_xxxxx
   ```

---

## 5. 白名单用户 ID（可选）

如果只想让自己使用机器人，配置白名单防止其他人"蹭"LLM 配额。

1. 给机器人发一条消息
2. 启动 gitscout 后看日志中的 `sender_id`，或从飞书开放平台事件列表获取
3. open_id 形如 `ou_xxxxxxxxxxxxx`
4. 填入 `.env`：
   ```
   FEISHU_ALLOWLIST=["ou_xxxxx"]
   ```
   留空（或注释掉）则所有人都可以用。

---

## 最终检查清单

配完后你的 `.env` 文件应该长这样（以 DeepSeek 为例）：

```bash
# ---------- 飞书（必填）----------
FEISHU_APP_ID=cli_xxxxxxxxxxxx
FEISHU_APP_SECRET=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
FEISHU_TARGET_CHAT_ID=ou_xxxxxxxxxxxxx
FEISHU_ALLOWLIST=["ou_xxxxxxxxxxxxx"]

# ---------- GitHub ----------
GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx

# ---------- LLM ----------
DEFAULT_PROVIDER=deepseek
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# ---------- 推送配置（用默认即可）----------
PUSH_HOUR=9
PUSH_MINUTE=0
TOP_N=5
CANDIDATE_MIN_STARS=50
CANDIDATE_WINDOW_DAYS=14
```

---

## 验证一切就绪

```bash
# 激活你的 conda 环境
conda activate cat_dev

# 进入项目目录
cd D:\xiangmu\cat

# 先跑一遍测试看环境是否正常
pytest tests/ -x -q

# 如果测试全绿，直接启动
python -m gitscout.main
```

启动后去飞书给机器人发"你好"，如果机器人回复了，就说明一切正常。每天 9:00 会自动推送日报。

---

## 常见坑

| 现象 | 可能原因 | 解决 |
|------|---------|------|
| 发消息无回复 | 飞书应用没发布 | 回 1.6 步发布 |
| 发消息无回复 | 权限没开通 | 回 1.4 逐个检查 |
| 发消息无回复 | 事件没订阅 | 回 1.5 加 `im.message.receive_v1` |
| 发送消息报错 | `im:message:send_as_bot` 没开 | 回 1.4 开通 |
| LLM 调用失败 | API Key 没充值 | DeepSeek 余额页面充值 |
| GitHub 搜索报 403 | 未认证请求超限 | 加 GITHUB_TOKEN |
| Docker 启动后 `/app/data` 不可写 | 宿主机目录权限 | `chown 1000:1000 data/` |
