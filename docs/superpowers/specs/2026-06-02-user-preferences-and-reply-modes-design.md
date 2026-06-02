# MVP-05 User Preferences and Reply Modes Design

## 1. Goal

Add persistent user preferences so the Agent can adapt its reply behavior and
scheduled deliveries without increasing notification anxiety.

This milestone completes the V0.1 Context / Memory loop for:

- Quiet or active reply mode
- Quick Awareness digest time
- Nightly Deep Learning time
- Fixed `Asia/Shanghai` timezone
- Instant-news preference storage
- Active-mode processing-completion notifications

Instant-news delivery is intentionally not enabled in V0.1. The preference is
stored now, but the threshold and delivery behavior will be decided after a
14-day self-use validation.

## 2. Product Rules

### 2.1 Default Preferences

Each Feishu user receives default preferences when settings or scheduling first
needs them:

| Field | Default |
| --- | --- |
| `reply_mode` | `quiet` |
| `quick_digest_time` | `08:30` |
| `nightly_learning_time` | `20:30` |
| `timezone` | `Asia/Shanghai` |
| `instant_news_enabled` | `false` |

V0.1 stores the timezone but does not expose a timezone-editing command.

### 2.2 Reply Modes

| Mode | Link Intake | Processing Completion |
| --- | --- | --- |
| Quiet | Immediately reply `已收下，正在整理。` | No completion notification |
| Active | Immediately reply `已收下，正在整理。` | Send queue label and one-line summary |

Active-mode completion example:

```text
已整理完成，进入快速知晓队列。
摘要：……
```

For unreadable content, the Agent must not invent a summary. It sends an honest
status message such as:

```text
已整理完成。暂时没有读取到可用正文，我会先保存链接。
```

### 2.3 Instant-News Preference

Users may enable or disable the instant-news preference:

```text
开启即时新闻提醒
关闭即时新闻提醒
```

V0.1 persists and displays the preference but does not automatically send
instant-news notifications. The threshold and delivery behavior require real
usage evidence.

## 3. User Commands

### 3.1 Direct Commands

```text
查看设置
切换到安静模式
切换到积极模式
开启即时新闻提醒
关闭即时新闻提醒
设置早间简报时间 08:30
设置晚间学习时间 20:30
```

`查看设置` returns:

```text
当前设置
- 回复模式：安静模式
- 早间简报：08:30
- 晚间学习：20:30
- 即时新闻提醒：关闭
- 时区：北京时间
```

### 3.2 Guided Time Editing

Users may start a guided flow:

```text
修改推送时间
```

The Agent replies:

```text
你想修改哪项？
- 早间简报
- 晚间学习

发送“取消修改”可退出。
```

The user replies `早间简报` or `晚间学习`, then enters a valid `HH:MM` value.
The Agent persists and echoes the updated preference.

Guided-edit state is persisted so the flow survives process interruption.
`取消修改` exits the flow. Invalid values receive a restrained retry prompt.

## 4. Harness Architecture

```mermaid
flowchart TD
    U["Feishu user"] --> C["Channel Adapter"]
    C --> I["Command Intake"]
    I --> P["User Preference Service"]
    P <--> M["Context / Memory<br/>user_preferences"]
    M --> S["Lifecycle Scheduler"]
    S --> J["Durable Delivery Jobs"]
    J --> A["Real-world Action<br/>scheduled delivery"]

    C --> L["Durable process_link Job"]
    L --> E["Execution<br/>parse and classify"]
    E --> V["Verification<br/>reliability and queue rules"]
    V --> N{"Active mode?"}
    N -->|"No"| Q["Quiet completion"]
    N -->|"Yes"| G["Governance<br/>verified summary only"]
    G --> R["Real-world Action<br/>completion notification"]

    P --> T["Trace and Audit"]
    R --> T
```

Harness responsibilities:

| Layer | Responsibility |
| --- | --- |
| Channel Adapter | Receive settings commands and return concise replies |
| Context / Memory | Persist preferences and guided-edit state |
| Lifecycle | Schedule each user's digest and learning delivery at configured times |
| Execution | Continue parsing and classifying accepted links in durable Jobs |
| Verification | Reuse reliability and queue checks before notifications |
| Governance | Never summarize unreadable content; do not activate instant news yet |
| Real-world Action | Send active-mode completion notifications |
| Observability / Audit | Record preference changes and completion notifications |

## 5. Data Model

Add `user_preferences`:

| Field | Type | Rule |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `user_id` | String | Unique Feishu sender ID |
| `reply_mode` | String | `quiet` or `active` |
| `quick_digest_time` | String | Valid `HH:MM`, default `08:30` |
| `nightly_learning_time` | String | Valid `HH:MM`, default `20:30` |
| `timezone` | String | Default and V0.1 fixed value `Asia/Shanghai` |
| `instant_news_enabled` | Boolean | Default `false`; stored but not acted upon |
| `guided_edit_step` | String | Empty, `choose_delivery`, `quick_digest_time`, or `nightly_learning_time` |
| `created_at` | Datetime | Creation time |
| `updated_at` | Datetime | Last update |

The preference service owns default creation, validation, reads, updates, and
guided-flow transitions. Other layers must not duplicate preference defaults.

## 6. Scheduling Rules

The Scheduler reads each known user's preferences before creating daily Jobs.

- Quick Awareness: enqueue when user-local time reaches
  `quick_digest_time`.
- Deep Learning: enqueue when user-local time reaches
  `nightly_learning_time`.
- Use the existing per-user, per-day dedupe keys.
- Use stored timezone for conversion. V0.1 always stores `Asia/Shanghai`.
- Existing users receive defaults automatically.

## 7. Processing-Completion Notification

After `process_link` completes its pipeline:

1. Read the user's preferences.
2. If `reply_mode` is `quiet`, stop without sending a completion notification.
3. If `reply_mode` is `active`, format a verified completion message.
4. Include the resolved queue label.
5. Include a one-line summary only when the parsed and classified content
   contains a verified source-grounded summary.
6. Send via Feishu.
7. Record Trace and Audit evidence.

Duplicate links do not create a second content record. When active mode is
enabled, the completion reply may state that the item was already saved.

## 8. Error Handling

- Invalid `HH:MM` input: reject without changing stored values.
- Invalid guided-flow reply: keep the current step and prompt again.
- `取消修改`: clear guided state.
- Missing preferences: create defaults.
- Unreadable content: send no summary.
- Feishu send failure inside a background Job: let the durable Job retry.
- Instant-news preference enabled: store and display it, but send no immediate
  news notification in V0.1.

## 9. Observability and Audit

Record:

- Default preference creation
- Reply-mode changes
- Delivery-time changes
- Instant-news preference changes
- Guided-flow start, completion, and cancellation
- Active-mode completion notification sent
- Active-mode completion notification failure through existing Job retry traces

## 10. Test Scope

Automated tests cover:

- Default preference creation
- Persistent quiet and active mode changes
- Instant-news preference persistence without instant delivery
- Direct time commands
- Guided time editing
- Invalid time input
- Cancellation
- Resumption after service reconstruction
- Scheduler behavior for custom user times
- Existing daily Scheduler dedupe behavior
- Quiet mode without completion notification
- Active mode with queue label and grounded one-line summary
- Active mode without fabricated summary for unreadable content
- Trace and Audit records for preference changes and completion notification

Manual Feishu validation covers:

1. `查看设置`
2. `切换到积极模式`
3. Share one readable WeChat article and receive a completion notification
4. `修改推送时间`
5. Complete one guided time update
6. `开启即时新闻提醒`
7. Confirm settings display changes without receiving an immediate alert
8. `切换到安静模式`
9. Share another readable link and confirm no completion notification is sent

## 11. Out of Scope

- Timezone editing UI
- Instant-news delivery threshold
- Automatic instant-news notifications
- Feishu bot native menus
- Onboarding questions
- Feedback capture
- Multi-user external-test hardening
