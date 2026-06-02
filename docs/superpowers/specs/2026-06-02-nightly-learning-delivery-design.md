# Nightly Learning Delivery Design

## 1. Goal

Deliver one verified Deep Learning session per user each day at `20:30`.
Reuse the existing stepwise active-recall session so the first push contains
only question `1/N`.

## 2. Flow

```mermaid
flowchart LR
    A["Worker scheduler scan"] --> B{"Today's 20:30 Job exists?"}
    B -->|"No and due"| C["Enqueue nightly_learning_delivery"]
    C --> D["Worker executes Job"]
    D --> E["Select latest eligible undelivered content"]
    E --> F["Create Learning Session"]
    F --> G["Send question 1/N proactively"]
    G --> H["Persist Delivery, Trace, and Audit"]
```

## 3. Internal Test Command

The Feishu command below invokes the same delivery service immediately:

```text
测试晚间推送
```

Test delivery does not consume the formal daily quota.

## 4. Delivery Model

`deliveries` stores:

| Field | Meaning |
| --- | --- |
| `user_id` | Channel user identity |
| `content_id` | Delivered Deep Learning content |
| `learning_session_id` | Stepwise session started for the delivery |
| `delivery_type` | `nightly_learning` or `nightly_learning_test` |
| `delivery_date` | User-local delivery date |
| `chat_id` | Feishu conversation |
| `status` | `pending`, `sent`, or `failed` |
| `sent_at` | Optional send time |
| `payload_json` | Sent text snapshot |

## 5. Governance

- Formal delivery occurs at most once per user per day.
- Only content with at least three verified questions is eligible.
- Content already delivered formally is not selected again.
- An active session is resumed rather than replaced.
- Empty queues do not create user-visible messages.
- Send failures leave Delivery, Trace, and Audit evidence and fail the Job so
  the Worker retry policy applies.
- V0.1 uses the fixed `Asia/Shanghai` timezone and `20:30` delivery time.

## 6. Scope

Included:

- Delivery model
- Nightly delivery service
- `nightly_learning_delivery` Job
- Worker-side scheduler scan
- Internal Feishu test command
- Trace, Audit, and tests

Deferred:

- User-configurable delivery time
- User timezone settings
- Feishu interactive cards
- Personalized content ranking
