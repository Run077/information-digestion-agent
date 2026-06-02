# Quick Awareness Digest Design

## 1. Goal

Deliver a restrained `08:30` digest containing up to three worthwhile
Quick Awareness items from the previous calendar day.

## 2. Flow

```mermaid
flowchart LR
    A["Worker scheduler scan"] --> B{"Today's 08:30 Job exists?"}
    B -->|"No and due"| C["Enqueue quick_awareness_digest"]
    C --> D["Read previous-day quick_awareness items"]
    D --> E["Filter reliable A/B evidence"]
    E --> F["Rank by timeliness and value"]
    F --> G["Select up to 3"]
    G --> H["Send Feishu digest"]
    H --> I["Persist Delivery, Trace, and Audit"]
```

## 3. Internal Test Command

```text
测试快速知晓简报
```

The command immediately runs the same digest service. Test deliveries may
repeat and do not consume the formal daily quota.

## 4. Governance

- Only `quick_awareness` content is eligible.
- Only `A/B` reliability levels are eligible.
- Formal delivery uses the previous `Asia/Shanghai` calendar day.
- At most three items are delivered.
- Empty queues produce no proactive message.
- Ranking sorts by `timeliness_score`, then `value_score`, then newest ID.
- Summaries are stored Agent Brain summaries grounded in parsed source text.
- Formal digest delivery occurs at most once per user per day.
- Event merging, defer-once ranking, and exceptional immediate alerts remain
  deferred refinements.

## 5. Scope

Included:

- Quick Awareness digest service
- `quick_awareness_digest` Job
- Worker-side `08:30` scheduling
- Reuse of Delivery history
- Internal Feishu test command
- Trace, Audit, and tests

Deferred:

- Duplicate-event merge
- High-value defer-once rule
- Exceptional immediate alerts
- Configurable user delivery time
