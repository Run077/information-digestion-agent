# Information Digestion Agent Stage 3.4 Preview and Fast Acknowledgement Design

## 1. Goal

Improve the user-facing learning-question preview and prevent real model latency
from delaying link-submission acknowledgement.

## 2. Preview Format

`查看学习题` returns a readable plain-text preview:

```text
深度学习题库
《Article title》
共 4 题

──────────
第 1 题
Question

【参考答案】
Answer

【原文依据】
“Short evidence excerpt...”
```

Rules:

- Every question has an explicit ordinal.
- Labels and whitespace separate question, answer, and evidence.
- `出处` is renamed to `原文依据`.
- Evidence is shortened for readability while remaining a verbatim prefix of
  the verified local evidence chunk.
- Plain text remains the V0.1 delivery format. Interactive cards are deferred.

## 3. Fast Acknowledgement Flow

```mermaid
flowchart LR
    A["Receive link"] --> B["Save inbound message"]
    B --> C["Immediately reply: 已收下，正在整理"]
    C --> D["Start background processing"]
    D --> E["Parse source"]
    E --> F["DeepSeek classification"]
    F --> G["Question generation and verification"]
    G --> H["Persist content, questions, Trace, and Audit"]
```

Rules:

- Link acknowledgement is sent before parsing and external model calls.
- Background processing uses a separate database session.
- Background exceptions are recorded as Trace and Audit events.
- The final queue result is not pushed immediately; users may inspect it with
  `查看学习题`, and later versions will reuse it for scheduled delivery.
- Commands such as `查看学习题` continue to return their final response directly.
