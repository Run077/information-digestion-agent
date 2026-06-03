# MVP-07 Feedback Capture Design

## 1. Goal

Add lightweight feedback capture for delivered Quick Awareness and Deep Learning
content.

This milestone records user feedback as an independent event stream. It does
not change ranking, classification, delivery frequency, or model behavior yet.

## 2. Supported Feedback

Users can send:

```text
有用
没用
跳过
不感兴趣
分类不对
有用 1
没用 2
不感兴趣 3
分类不对 1
```

Feedback types:

| User text | Stored type |
| --- | --- |
| `有用` | `useful` |
| `没用` | `not_useful` |
| `跳过` | `skipped` |
| `不感兴趣` | `not_interested` |
| `分类不对` | `wrong_category` |

Completion reply:

```text
已记录：第 1 条，有用。
```

## 3. Attribution Rules

Feedback is attributed to a delivered item within the last 7 days.

Eligible Delivery types:

- `quick_awareness_digest`
- `quick_awareness_digest_test`
- `nightly_learning`
- `nightly_learning_test`

Rules:

- If a command includes a position, such as `有用 2`, use that position.
- If no position is given and the latest eligible Delivery has one content
  item, use that item.
- If no position is given and the latest eligible Delivery has multiple content
  items, use position `1`.
- For Quick Awareness digests, positions map to
  `Delivery.payload_json["content_ids"]`.
- For Deep Learning deliveries, position is always `1` and maps to
  `Delivery.content_id`.
- If the requested position is out of range, reply:
  ```text
  没有找到第 5 条可反馈内容。
  ```
- If there is no eligible Delivery in the last 7 days, reply:
  ```text
  最近没有可反馈的推送内容。
  ```

## 4. Category-Correction Flow

When the user sends:

```text
分类不对 2
```

The Agent records a pending feedback event, then asks:

```text
你觉得第 2 条更应该归到哪一类？

1. 快速知晓
2. 深度学习
3. 待体验
4. 认知沉淀
5. 低价值归档
```

The next valid `1-5` answer completes the event:

```text
已记录：第 2 条，分类应为深度学习。
```

Invalid answers preserve the pending correction state and ask the user to choose
again.

Existing commands and link intake continue to work while a correction is
pending. V0.1 does not automatically re-run classification or change rankings.

## 5. Data Model

Add `feedback_events`:

| Field | Type | Rule |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `user_id` | String | Feishu sender ID |
| `content_id` | Integer | Feedback target |
| `delivery_id` | Integer | Delivery that exposed the content |
| `delivery_type` | String | Delivery type snapshot |
| `feedback_type` | String | `useful`, `not_useful`, `skipped`, `not_interested`, `wrong_category` |
| `position` | Integer | 1-based display position |
| `correct_queue_type` | String | Only filled for category corrections |
| `status` | String | `recorded`, `pending_correction`, or `completed` |
| `raw_text` | Text | Original user text |
| `created_at` | Datetime | Creation time |
| `updated_at` | Datetime | Last update |

Multiple feedback events for the same content are allowed. The system records
what the user actually did rather than overwriting earlier signals.

## 6. Harness Architecture

```mermaid
flowchart TD
    U["User feedback text"] --> C["Channel Adapter"]
    C --> I["Task Intake<br/>parse action and optional position"]
    I --> R["Context / Memory<br/>recent eligible Deliveries"]
    R --> A["Attribution<br/>Delivery -> Content"]
    A --> F["Feedback Layer<br/>feedback_events"]
    F --> G{"Wrong category?"}
    G -->|"No"| O["Real-world Action<br/>confirm feedback"]
    G -->|"Yes"| P["Governance Loop<br/>pending correction"]
    P --> Q["User chooses correct category"]
    Q --> F
    F --> T["Observability / Audit"]
```

Harness responsibilities:

| Layer | Responsibility |
| --- | --- |
| Channel Adapter | Route feedback commands and correction answers |
| Task Intake | Parse feedback action and optional position |
| Context / Memory | Find eligible Delivery and target Content within 7 days |
| Feedback | Persist event stream |
| Governance Loop | Hold and complete category-correction state |
| Real-world Action | Confirm what was recorded |
| Observability / Audit | Record attribution, failure, and completion evidence |
| Evolution | Store signals only; do not change ranking yet |

## 7. Routing Rules

Routing priority:

1. Save inbound message idempotently.
2. Existing learning, test, help, onboarding, preference, and link routes keep
   their current priority.
3. If there is a pending category correction and the message is a valid `1-5`
   answer, complete the correction.
4. If the message matches a feedback command, record feedback.
5. Existing fallback reply remains unchanged.

This prevents feedback state from blocking normal link sharing or existing
commands.

## 8. Error Handling

- No eligible Delivery: return `最近没有可反馈的推送内容。`
- Position out of range: return `没有找到第 N 条可反馈内容。`
- Missing target content: return `没有找到可反馈内容。`
- Invalid category-correction answer: keep pending state and ask again.
- Multiple feedback events: record all events.
- Delivery older than 7 days: ignore for attribution.

## 9. Observability and Audit

Record:

- Feedback attributed
- Feedback recorded
- Feedback attribution failed
- Category correction requested
- Category correction completed
- Invalid category correction answer

Trace and Audit should include:

- User ID
- Delivery ID and type
- Content ID
- Position
- Feedback type
- Correct queue type when available

## 10. Test Scope

Automated tests cover:

- Quick Awareness feedback by position.
- Deep Learning feedback without position.
- No-position default to latest Delivery position `1`.
- 7-day attribution window.
- Position out of range.
- No eligible Delivery.
- Category correction pending and completion.
- Invalid category correction answer.
- Existing commands during pending correction.
- Link intake during pending correction.
- Multiple events for the same content.
- Trace and Audit records.

Manual Feishu validation covers:

1. Use `测试快速知晓简报`, then send `有用 1`.
2. Send `没用 2` if the digest has at least two items.
3. Use `测试晚间推送`, then send `有用`.
4. Send `分类不对 1`.
5. Choose a correct category with `2`.
6. Confirm settings and link sharing still work during pending correction.

## 11. Out of Scope

- Ranking changes based on feedback
- Immediate category mutation on Content
- Re-running classification
- Feedback buttons or Feishu interactive cards
- Feedback analytics dashboard
- Deletion or export workflows
