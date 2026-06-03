# MVP-08 Feishu Native Menu and Interactive Cards Design

## 1. Goal

Upgrade the Feishu user experience from command-heavy text interaction to
clickable native entry points.

This milestone keeps existing business services unchanged where possible. Menu
clicks and card button clicks should map to the same command actions that
already work through text messages.

## 2. Scope

Build this in three steps:

1. Feishu native menu entry points.
2. Deep Learning interactive cards.
3. Lightweight content feedback cards.

Out of scope for this milestone:

- Ranking or recommendation changes based on feedback.
- Rich multi-screen card apps.
- Full card personalization.
- Replacing text fallback messages.

## 3. Feishu Native Menu

Menu items:

| Menu label | Internal action | Equivalent text command |
| --- | --- | --- |
| `开始学习` | `start_learning` | `开始学习` |
| `快速知晓` | `quick_awareness_digest` | `测试快速知晓简报` for V0.1 manual validation |
| `查看设置` | `view_settings` | `查看设置` |
| `完善偏好` | `complete_preferences` | `完善偏好` |

The user still configures the menu in the Feishu developer console. The code
side handles the menu event and routes it through the same command processor.

## 4. Deep Learning Cards

When a user starts or resumes a learning session, the Agent should send an
interactive card when the channel supports cards.

Question card:

- Title: `深度学习`
- Content title
- Progress: `第 X/Y 题`
- Question text
- Buttons:
  - `查看答案`
  - `结束学习`

Answer card:

- Title: `第 X 题参考答案`
- Reference answer
- Original evidence excerpt
- Buttons:
  - `下一题`
  - `结束学习`

If card sending fails, send the existing text reply.

## 5. Content Feedback Cards

Start with cards attached to processing completion notifications and Quick
Awareness digest items.

Buttons:

| Button | Internal action | Existing feedback behavior |
| --- | --- | --- |
| `有帮助` | `feedback_useful` | `有用` |
| `分类不对` | `feedback_wrong_category` | `分类不对 N` |
| `太长了` | `feedback_too_long` | Map to `没用` in V0.1; add a dedicated feedback type in a later data-model iteration |

For multi-item digests, each button payload should include the 1-based item
position. The content ID is included when the card is created from a known
content record.

## 6. Architecture

```mermaid
flowchart TD
    U["User clicks menu or card button"] --> C["Feishu Channel Adapter"]
    C --> N["Event Normalizer"]
    N --> R["Feishu Action Router"]
    R --> A["Existing Business Command"]
    A --> S["Service Layer"]
    S --> O["Real-world Action<br/>text or card reply"]
    S --> T["Observability / Audit"]
```

Harness responsibilities:

| Layer | Responsibility |
| --- | --- |
| User / Trigger | Click menu or card button instead of typing commands |
| Task Intake | Normalize Feishu event payload into an internal action |
| Orchestration | Route the internal action to existing command handlers |
| Context | Reuse current user, delivery, content, and learning session state |
| Tools | Feishu send-text and send-card capabilities |
| Governance | Reject unknown actions and preserve idempotency |
| Execution | Run existing service functions |
| Real-world Action | Send card reply when possible, text fallback when needed |
| Observability | Record action received, routed, sent, and failed |
| Audit | Store user-triggered action evidence |
| Feedback | Route card feedback into existing feedback event stream |
| Evolution | Keep card templates small and easy to extend |

## 7. Routing Rules

Routing priority:

1. Save inbound event idempotently when an external event ID is available.
2. Normalize text messages, menu clicks, and card clicks into one internal
   action shape.
3. Route menu actions before fallback text replies.
4. Route learning card actions through the existing learning session service.
5. Route feedback card actions through the existing feedback service.
6. Unknown actions return a short text fallback:

```text
这个操作暂时还不支持。
```

## 8. Error Handling

- Feishu card API unavailable: send the existing text reply.
- Unknown menu key: reply `这个操作暂时还不支持。`
- Unknown card action: reply `这个操作暂时还不支持。`
- Missing learning session: reuse existing learning service reply.
- Missing feedback target: reuse existing feedback attribution failure reply.
- Duplicate event: ignore duplicate processing.

## 9. Observability and Audit

Record trace events for:

- Native menu action received.
- Card action received.
- Action routed to command.
- Card sent.
- Card send failed and text fallback used.
- Unsupported action.

Audit records should include:

- User ID.
- Chat ID.
- External event ID when Feishu provides one.
- Action key.
- Action source: `text`, `menu`, or `card`.
- Related content ID, delivery ID, or learning session ID when the routed
  action has a known target.

## 10. Test Scope

Automated tests cover:

- Menu action routes to `开始学习`.
- Menu action routes to Quick Awareness digest test in V0.1.
- Menu action routes to settings and onboarding preference commands.
- Learning card action `查看答案`.
- Learning card action `下一题`.
- Learning card action `结束学习`.
- Unknown action fallback.
- Text command behavior remains unchanged.
- Card send failure falls back to text.

Manual Feishu validation covers:

- Menu click starts learning.
- Menu click requests Quick Awareness digest.
- Menu click shows settings.
- Menu click starts preference completion.
- Learning cards show expected buttons.
- Learning card buttons advance the session correctly.
- Feedback buttons record expected feedback.

## 11. Implementation Notes

Use a small action router instead of spreading Feishu event handling across
multiple services.

Suggested modules:

- `app/channels/feishu_actions.py`: action payload constants and normalization.
- `app/services/action_router.py`: route normalized actions to existing services.
- `app/channels/feishu_cards.py`: card template builders.

Existing text commands remain the source of truth for business behavior.
