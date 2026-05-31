# Information Digestion Agent

An Agent that helps users digest saved content, reduce missed information, and lower information anxiety.

## Current Stage

The project is implementing the first V0.1 Harness skeleton.

## Documents

- [V0.1 Product Design](docs/superpowers/specs/2026-05-31-information-digestion-agent-design.md)
- [V0.1 Technical Feasibility](docs/research/2026-05-31-v0.1-technical-feasibility.md)
- [V0.1 Implementation Plan](docs/plans/2026-05-31-v0.1-implementation-plan.md)

## Next Step

Run the local skeleton and connect the Feishu bot.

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

The application uses the official Feishu Python SDK channel module to establish a WebSocket long connection. After startup, send a direct message to the Feishu bot. The first implemented response is:

```text
已收下。我会整理好，在合适的时间提醒你。
```

After receiving one message, copy its chat ID into `FEISHU_TEST_CHAT_ID` and verify proactive delivery:

```bash
.venv/bin/python scripts/send_feishu_test.py
```

## Verification

```bash
.venv/bin/pytest
```
