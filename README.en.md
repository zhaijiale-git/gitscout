# gitscout

> A Feishu-resident GitHub radar agent: a personalized daily digest, multi-turn follow-ups, preference memory, and a feedback-driven interest profile.

[![中文](https://img.shields.io/badge/lang-中文-red)](README.md)
[![English](https://img.shields.io/badge/lang-English-blue)](README.en.md)

![Tests](https://img.shields.io/badge/tests-87%20passing-brightgreen)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## Why

GitHub discovery is noisy. Results are ranked by stars, not by what a developer is actually working on, and a daily manual scan is expensive. gitscout turns discovery into a closed loop inside Feishu:

```
collect → dedup → LLM score → card → deep dive → follow-up → remember → feedback → profile
```

It runs as a single Python process with SQLite and Feishu's long connection, so it needs no public callback URL.

## Features

| Feature | Description |
|---|---|
| Daily report | APScheduler scans GitHub, ranks candidates with an LLM, and sends a Feishu card at 09:00 |
| LLM scoring | Scores candidates against the interest profile and writes a two-paragraph project brief |
| Structured detail card | “Deep dive” returns what / capabilities / scenarios / caveats instead of a raw README dump |
| Multi-turn | Card buttons and free-form chat share the same conversation thread |
| Preference memory | “I like Rust” / “remember I use macOS” is persisted and used later |
| Feedback loop | 👍/👎 feedback rewrites the interest profile incrementally after a threshold |
| Graceful fallback | On model failure the report falls back to star order and labels “LLM unavailable” |
| Dashboard | Overview, events, recommendations, preferences, profile, scheduler |

## Architecture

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

## Design highlights

- **Feishu long connection without a public URL.** The trade-off is Feishu's cluster push: multiple app processes receive events randomly, so a single-instance file lock prevents that class of bugs.
- **LLM scoring with a rubric.** Candidates are capped at 40 to control output length and cost; invalid JSON is retried once, then the report falls back to star order.
- **Structured detail cards.** README is truncated to 8k, the model returns a 250–400 character structured JSON, and the card renders four sections with quick follow-ups.
- **Prompt guardrails.** Pure JSON output, code-fence stripping, incremental profile updates validated against empty/shrunken/non-Markdown output.
- **Reliability.** Daily idempotency, placeholder messages deleted after the answer, compatibility with both `CardActionEvent` (lark_oapi 1.9+) and `P2CardActionTrigger`, and a dashboard event log.

More detail: [docs/DESIGN.md](docs/DESIGN.md).

## Quick start

### Docker

```bash
cp .env.example .env
# fill FEISHU_APP_ID / FEISHU_APP_SECRET / FEISHU_TARGET_CHAT_ID
# and DEEPSEEK_API_KEY (or VOLCENGINE_API_KEY)
docker compose up -d
```

### Local

```bash
git clone https://github.com/zhaijiale-git/gitscout.git
cd gitscout
uv sync
cp .env.example .env
uv run python -m gitscout.main
```

Dashboard: `http://localhost:8765`. Feishu permission/event setup: [SETUP_GUIDE.md](SETUP_GUIDE.md).

## Testing

```bash
uv run pytest -q
```

87 tests cover configuration, GitHub client, pipeline, scorer, cards, Feishu receiver/sender, memory, scheduler, observability, boundaries and stress scenarios. CI runs the same suite on push/PR.

## Limitations

- Single user/bot; no multi-tenant isolation
- Feishu-only; no web/CLI entry point
- SQLite local storage; no vector memory
- Detail cards are click-triggered, not streamed

## License

MIT. See [LICENSE](LICENSE).
