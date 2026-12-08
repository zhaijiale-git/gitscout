# gitscout

> A Feishu-resident GitHub radar agent: a personalized daily digest, multi-turn follow-ups, preference memory, and a feedback-driven interest profile.

[![中文](https://img.shields.io/badge/lang-中文-red)](README.md)
[![English](https://img.shields.io/badge/lang-English-blue)](README.en.md)

![Tests](https://img.shields.io/badge/tests-87%20passing-brightgreen)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## 1. Why

GitHub discovery is noisy. Search results are ranked by stars, not by what a developer is actually working on; a daily manual scan is expensive. gitscout turns discovery into a closed loop inside Feishu:

```
collect → dedup → LLM score → card → deep dive → follow-up → remember → feedback → profile
```

The project is intentionally small and deployable: one Python process, SQLite, Feishu long connection, no public callback URL required.

## 2. Features

| Feature | Description |
|---|---|
| Daily report | APScheduler triggers a GitHub scan, LLM ranking, and a Feishu interactive card at 09:00 |
| Multi-source collection | Searches several interest keywords; one source failing does not break the others |
| LLM scoring | Scores candidates against the interest profile and writes a two-paragraph project brief |
| Structured detail card | “深入了解” produces a card with what / capabilities / scenarios / caveats, not a raw README dump |
| Multi-turn follow-ups | Card buttons and free-form chat share the same conversation thread |
| Preference memory | “I like Rust” / “remember I use macOS” is persisted and used in later answers |
| Feedback loop | 👍/👎 accumulates; after a threshold the interest profile is rewritten incrementally |
| Graceful fallback | If the model fails, the report falls back to star order and labels “LLM unavailable” |
| Idempotent push | One report per day; restarting the process does not re-send |
| Dashboard | Overview, events, recommendations, preferences, profile, scheduler at `http://localhost:8765` |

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

| Layer | Responsibility |
|---|---|
| `channels/feishu` | WebSocket lifecycle, inbound messages/card actions, outbound text/cards |
| `report/pipeline` | collect → dedup → score → render → send → record, with daily idempotency |
| `report/scorer` | LLM scoring with rubric, candidate cap, JSON retry, star fallback |
| `agent` | deepagents agent, GitHub/history/memory tools, profile injection |
| `memory` | SQLite recommendations/feedback/preferences, `profile.md`, LangGraph checkpointer |
| `server` | FastAPI dashboard |
| `scheduler` | APScheduler cron |

More detail: [Design notes](docs/DESIGN.md).

## 4. Design highlights

- **Feishu long connection, no public URL.** The trade-off is Feishu’s cluster push: multiple app processes would receive events randomly. A single-instance file lock (`data/gitscout.lock`) prevents that class of bugs.
- **LLM scoring with a rubric, not star sort.** Candidates are capped at 40 to control output length/cost; JSON parsing is retried, then falls back to star order.
- **Structured detail cards.** The detail flow truncates README to 8k, asks for a 250–400 character structured JSON, and renders a four-section card with quick follow-ups.
- **Prompt guardrails.** Scoring and detail prompts require pure JSON; code fences are stripped; profile updates are incremental and validated against empty/shrunken/non-Markdown output.
- **Memory layers.** LangGraph checkpointer for conversation, `profile.md` for the scoring profile, SQLite for recommendations/feedback/preferences.
- **Reliability.** Daily idempotency, placeholder messages that are deleted after the answer, card-action compatibility for `CardActionEvent` (lark_oapi 1.9+) and `P2CardActionTrigger`, and a dashboard event log.

## 5. Quick start

### Docker (recommended for deployment)

```bash
cp .env.example .env
# fill FEISHU_APP_ID / FEISHU_APP_SECRET / FEISHU_TARGET_CHAT_ID
# and DEEPSEEK_API_KEY (or VOLCENGINE_API_KEY)
docker compose up -d
docker compose logs -f gitscout
```

### Local development

```bash
git clone https://github.com/zhaijiale-git/gitscout.git
cd gitscout
uv sync
cp .env.example .env
# edit .env
uv run python -m gitscout.main
```

The dashboard is at `http://localhost:8765`. Detailed Feishu app permission/event setup: [SETUP_GUIDE.md](SETUP_GUIDE.md).

### Feishu app requirements

- 企业自建应用 + 机器人能力
- 权限：`im:message:send_as_bot`、`im:message.p2p_msg:readonly`
- 事件：`im.message.receive_v1`（长连接）
- 回调：`card.action.trigger`（长连接）
- 发布应用版本后配置才生效

## 6. Configuration

All configuration is via environment variables / `.env`; see `.env.example` for the full list.

| Variable | Required | Default | Description |
|---|---|---|---|
| `FEISHU_APP_ID` | ✅ | — | Feishu app ID |
| `FEISHU_APP_SECRET` | ✅ | — | Feishu app secret |
| `FEISHU_TARGET_CHAT_ID` | ✅ | — | Report target (`ou_...` or `oc_...`) |
| `DEEPSEEK_API_KEY` | ✅* | — | DeepSeek API key |
| `VOLCENGINE_API_KEY` | ✅* | — | Volcengine Ark API key (alternative) |
| `DEFAULT_PROVIDER` | ❌ | `deepseek` | `deepseek` or `volcengine` |
| `GITHUB_TOKEN` | ❌ | — | Raises GitHub API rate limit |
| `PUSH_HOUR` / `PUSH_MINUTE` | ❌ | `9` / `0` | Daily report time |
| `TOP_N` | ❌ | `5` | Number of recommendations |
| `CANDIDATE_MIN_STARS` | ❌ | `50` | Minimum star count |
| `CANDIDATE_WINDOW_DAYS` | ❌ | `14` | Candidate time window |
| `FEISHU_ALLOWLIST` | ❌ | `[]` | Allowed user open_ids |

\* At least one LLM key is required, matching `DEFAULT_PROVIDER`.

## 7. Project structure

```
src/gitscout/
  config.py            # settings + provider resolution
  agent/model.py       # provider -> ChatOpenAI
  agent/detail.py      # structured detail generation
  agent/tools.py       # GitHub / history / preference tools
  agent/runner.py      # deepagents assembly + profile injection
  github/client.py     # async GitHub REST (search/readme)
  report/collector.py  # multi-source collection + failure isolation
  report/dedup.py      # dedup against history
  report/scorer.py     # LLM scoring + retry + star fallback
  report/card.py       # report/detail card rendering
  report/pipeline.py   # orchestration + daily idempotency + snapshot
  channels/feishu/     # receiver/sender
  memory/store.py      # SQLite: recommendations/feedback/preferences/events
  memory/profile.py    # profile.md + incremental rewrite + validation
  scheduler.py         # APScheduler cron
  server/              # FastAPI dashboard
  main.py              # asyncio single-process assembly
tests/                 # unit + integration + boundary + stress tests
web/                   # SIGNAL/NOISE dashboard
docs/                  # design notes, demo script, screenshots
```

## 8. Testing

```bash
uv run pytest -q
```

87 tests cover configuration, GitHub client, pipeline, scorer, cards, Feishu receiver/sender, memory, scheduler, observability, boundaries and stress scenarios. CI runs the same suite on push/PR.

## 9. Limitations & roadmap

**Current limitations**

- Single user/bot; no multi-tenant isolation
- Feishu-only; no web/CLI entry point
- SQLite local storage; no vector memory or cross-device sync
- Detail cards are click-triggered, not streamed
- GitHub API caching/rate limiting is minimal (a token raises the quota)

**Roadmap**

- Vector memory (Chroma/Qdrant) for preference retrieval
- Streaming cards (CardKit) to reduce perceived latency
- Multi-tenant/multi-bot isolation
- Larger offline evaluation set + prompt versioning
- MCP GitHub server integration (REST is the current default; MCP is scaffolded)

## 10. Demo

The dashboard is available at `http://localhost:8765` when the app is running. A 3-minute walkthrough video will be linked here after recording.

## License

MIT. See [LICENSE](LICENSE).
