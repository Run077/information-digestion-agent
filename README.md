# Information Digestion Agent

An Agent that helps users digest saved content, reduce missed information, and lower information anxiety.

## Current Stage

The V0.1 Harness skeleton now receives Feishu messages, stores them durably, and
routes shared links through source-specific parsers with trace and audit records.

## Documents

- [V0.1 Product Design](docs/superpowers/specs/2026-05-31-information-digestion-agent-design.md)
- [V0.1 Technical Feasibility](docs/research/2026-05-31-v0.1-technical-feasibility.md)
- [V0.1 Implementation Plan](docs/plans/2026-05-31-v0.1-implementation-plan.md)
- [Iteration Backlog and Long-term Project Memory](docs/product/iteration-backlog.md)

## Next Step

Send real Xiaohongshu and WeChat Official Account article links to the Feishu bot
and review the parser outcomes before adding semantic triage.

## Local Setup

Use Python `3.12+`.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
cp .env.example .env
```

Keep the Feishu `App Secret` only in `.env`. Never commit it.

Start the HTTP health service:

```bash
.venv/bin/uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health).

Start the Feishu WebSocket channel in another terminal:

```bash
.venv/bin/python -m app.channels.feishu_runner
```

Start the persistent background worker in a third terminal:

```bash
.venv/bin/python -m app.jobs.worker
```

Run an example job:

```bash
.venv/bin/python scripts/enqueue_echo.py
```

## Feishu Connection

Set these local `.env` values:

```text
FEISHU_ENABLED=true
FEISHU_APP_ID=cli_xxxxxxxxxxxxxxxx
FEISHU_APP_SECRET=replace_with_your_local_secret
```

The application uses the official Feishu Python SDK channel module to establish a WebSocket long connection. After startup, send a direct message to the Feishu bot. Plain text receives the basic acknowledgement:

```text
已收下。我会整理好，在合适的时间提醒你。
```

Shared links are normalized and routed separately:

- WeChat Official Account articles: extract public title, author, publish time, and body.
- Xiaohongshu links: best-effort extraction from the public share page.
- Other sources: preserve the link in the archive without pretending it was parsed.

Each accepted link receives an A/B/C/D confidence level based on recovered source
evidence. The first queue routing is intentionally conservative:

- `A`: `deep_learning_candidate`
- `B`: `quick_awareness`
- `C`: `pending_completion`
- `D`: `low_value_archive`

For `A/B` content, the Stage 3 Agent Brain now applies a verified semantic
classification after parsing. The first provider is a deterministic local Mock
Provider so that routing, governance rejection, fallback, Trace, and Audit
behavior can be validated before external model credentials are introduced.

For verified `A`-level Deep Learning content, Stage 3.2 prepares three cited
learning questions with a deterministic local generator. Preview the latest
verified set from Feishu with:

```text
查看学习题
```

## DeepSeek Provider

Stage 3.3 supports an explicit DeepSeek OpenAI-compatible Provider for
classification and learning-question generation. Keep the key only in local
`.env`:

```text
BRAIN_PROVIDER=deepseek
DEEPSEEK_API_KEY=replace_with_your_local_secret
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
DEEPSEEK_TIMEOUT_SECONDS=30
```

Use `BRAIN_PROVIDER=mock` for deterministic local development. Real Provider
failures never silently fall back to Mock output.

Link intake sends `已收下，正在整理。` immediately, then enqueues a durable
`process_link` Job. The separate Worker continues parsing, classification, and
question generation. The `查看学习题` preview uses numbered questions, labeled
answers, and shortened verified evidence excerpts.

Start an active-recall learning session from Feishu with:

```text
开始学习
```

Continue step by step with `查看答案`, `下一题`, `结束学习`, or `今晚跳过`.
Only one question is shown at a time, and learning progress is stored.

The Worker schedules one nightly Deep Learning delivery per user at `20:30`
(`Asia/Shanghai`). For internal validation, trigger the same delivery service
immediately from Feishu with:

```text
测试晚间推送
```

The Worker also schedules a restrained Quick Awareness digest at `08:30`
(`Asia/Shanghai`) using up to three reliable items from the previous day,
ranked by timeliness and value. For internal validation:

```text
测试快速知晓简报
```

After receiving one message, copy its chat ID into `FEISHU_TEST_CHAT_ID` and verify proactive delivery:

```bash
.venv/bin/python scripts/send_feishu_test.py
```

## Verification

```bash
.venv/bin/pytest
```
