# Durable Link Processing Jobs Design

## 1. Goal

Move link parsing, DeepSeek classification, and learning-question generation
out of the Feishu WebSocket process and into durable database-backed Jobs.

## 2. Flow

```mermaid
flowchart LR
    A["User sends link"] --> B["Feishu stores inbound message"]
    B --> C["Reply immediately: 已收下，正在整理"]
    C --> D["Enqueue process_link Job"]
    D --> E["Worker claims due Job"]
    E --> F["Parse -> classify -> generate -> verify"]
    F -->|"Success"| G["Mark Job completed"]
    F -->|"Failure"| H["Retry with exponential delay"]
    H -->|"Max attempts reached"| I["Mark Job failed"]
    J["Worker exits during processing"] --> K["Recover stale running Job"]
    K --> E
```

## 3. Responsibilities

### Feishu Channel

- Normalize and save inbound messages.
- Send immediate acknowledgement.
- Enqueue one `process_link` Job with user ID, chat ID, and text.
- Record enqueue Trace and Audit.
- Never call external parsing or model services directly.

### Worker

- Claim due Jobs.
- Support asynchronous Job handlers.
- Execute the existing Content Pipeline.
- Record completion, retry, and terminal-failure evidence.
- Recover stale `running` Jobs after the configured lock timeout.

## 4. Governance

- Link acknowledgement remains fast even when DeepSeek is slow.
- A process restart must not lose accepted work.
- Jobs retry with bounded exponential backoff.
- Terminal failures remain inspectable through Job state, Trace, and Audit.
- Existing content URL deduplication remains authoritative.

## 5. Configuration

```text
JOB_LOCK_TIMEOUT_SECONDS=120
```

## 6. Verification

Automated tests cover:

- Feishu link submission creates a `process_link` Job.
- The Worker can dispatch an async Job handler.
- A `process_link` Job executes the Content Pipeline.
- Failed Jobs retry and eventually become terminal failures.
- Stale `running` Jobs return to `pending`.
