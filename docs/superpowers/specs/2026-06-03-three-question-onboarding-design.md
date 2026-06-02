# MVP-06 Three-Question Onboarding Design

## 1. Goal

Add a restrained onboarding flow that learns enough about a user to support
future personalization without blocking the core link-saving workflow.

The flow should take about 30 seconds and record:

- Focus topics
- One primary goal
- Whether to keep default delivery times or customize them

This milestone collects profile context only. It does not change
classification, ranking, or instant-news behavior yet.

## 2. Product Rules

### 2.1 First Invitation

The first shared link always follows the existing durable intake flow:

```text
已收下，正在整理。
```

The link is enqueued immediately. The onboarding flow does not block parsing or
classification.

If the user has never received an onboarding invitation, send one additional
message:

```text
为了让后续整理更贴合你，我可以用 3 个问题了解你的偏好，大约需要 30 秒。

发送“开始引导”继续，或发送“跳过引导”暂时跳过。
```

Send the invitation only once. A skipped user is not reminded again after
future links.

### 2.2 Entry and Exit Commands

```text
开始引导
完善偏好
跳过引导
```

- `开始引导`: begin after an invitation or restart explicitly.
- `完善偏好`: restart from question 1 and overwrite the previous profile after
  successful answers.
- `跳过引导`: exit at any stage and set status to `skipped`.

Users may later send `完善偏好` even after skipping or completing onboarding.

### 2.3 Reply Mode

Onboarding keeps the existing default quiet mode. It does not ask an additional
reply-mode question.

## 3. Three Questions

### 3.1 Question 1: Focus Topics

```text
第 1/3 题
你最希望我帮你留意哪些内容？可多选，用空格分隔；也可以直接补充自定义主题。

1. AI 行业新闻
2. AI 产品与案例
3. AI 技术与方法
4. 城市活动与美食
5. 育儿与家庭
6. 认知与人生建议
```

Example answer:

```text
1 2 3 篮球
```

Rules:

- Resolve numeric options to labels.
- Accept custom text topics.
- Split on whitespace.
- Remove blank values and duplicates while preserving order.
- Reject answers with no valid topic.
- Reject custom topics longer than 30 characters.
- Allow at most 10 topics total.

### 3.2 Question 2: Primary Goal

```text
第 2/3 题
你最希望我优先帮你解决什么？请选择一个数字。

1. 跟进重要资讯，减少错过
2. 系统学习知识，减少收藏后不看
3. 发现值得体验的地点或活动
4. 沉淀长期有价值的观点
```

Rules:

- Accept only one numeric option from `1` to `4`.
- Invalid answers keep the current step.

### 3.3 Question 3: Delivery-Time Strategy

```text
第 3/3 题
是否使用默认推送时间？
早间简报 08:30，晚间学习 20:30

1. 使用默认时间
2. 自定义时间
```

Rules:

- Answer `1`: write `08:30` and `20:30`, complete onboarding.
- Answer `2`: complete profile onboarding and enter the existing persisted
  guided time-edit flow.
- Invalid answers keep the current step.

## 4. Harness Architecture

```mermaid
flowchart TD
    U["User shares first link"] --> C["Channel Adapter"]
    C --> A["Immediate acknowledgement"]
    C --> J["Durable process_link Job"]
    C --> P["Profile Service"]
    P <--> M["Context / Memory<br/>user_profiles"]
    P --> I{"Invitation already sent?"}
    I -->|"No"| N["Send one onboarding invitation"]
    I -->|"Yes"| Q["No repeated invitation"]

    U2["User starts onboarding"] --> C
    C --> P
    P --> S["Persisted three-question state"]
    S --> G["Governance<br/>validate and normalize answers"]
    G --> M
    M --> T["Trace and Audit"]
    S --> D{"Default or custom time?"}
    D -->|"Default"| E["Complete onboarding"]
    D -->|"Custom"| R["Reuse preference time-edit flow"]
```

Harness responsibilities:

| Layer | Responsibility |
| --- | --- |
| User / Trigger | Share the first link or send onboarding commands |
| Channel Adapter / Intake | Keep link intake non-blocking and route onboarding messages |
| Context / Memory | Persist profile answers, invitation state, and onboarding progress |
| Lifecycle | Invite once after the first link without delaying durable processing |
| Governance | Validate options, normalize topics, prevent repeated reminders |
| Observability / Audit | Record invitation, start, steps, skip, restart, and completion |
| Evolution | Collect context now; personalize ranking only after evidence exists |

## 5. Data Model

Add `user_profiles`:

| Field | Type | Rule |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `user_id` | String | Unique Feishu sender ID |
| `focus_topics` | JSON list | Normalized topic labels and custom values |
| `primary_goal` | String | One normalized primary-goal label |
| `onboarding_status` | String | `not_invited`, `invited`, `in_progress`, `completed`, or `skipped` |
| `onboarding_step` | String | Empty, `focus_topics`, `primary_goal`, or `delivery_time_strategy` |
| `created_at` | Datetime | Creation time |
| `updated_at` | Datetime | Last update |

Keep `user_profiles` separate from `user_preferences`:

- `user_profiles`: interests, goal, and onboarding state.
- `user_preferences`: reply mode, delivery times, timezone, instant-news
  preference, and persisted time-edit state.

## 6. Message Routing

Routing priority:

1. Save inbound Feishu message idempotently.
2. Handle existing learning and test commands.
3. Handle explicit onboarding commands.
4. Handle existing preference commands.
5. If the text contains a URL, acknowledge and enqueue the link first, then
   invite once if eligible.
6. If onboarding is in progress, treat remaining text as the current answer.
7. Use the generic fallback reply.

This preserves existing commands and ensures a URL is never mistaken for an
onboarding answer.

## 7. Interruption and Error Handling

- Process restart: resume from persisted onboarding step.
- Ordinary text during onboarding: validate it as the current answer.
- Existing command during onboarding: execute the command without losing
  onboarding progress.
- New URL during onboarding: accept and enqueue it; keep onboarding progress.
- `跳过引导`: set `skipped`, clear step, and stop future automatic invitations.
- `完善偏好`: restart from question 1.
- Invalid answer: keep current step and return a restrained retry prompt.
- Custom-time selection: complete onboarding, then start the existing persisted
  `修改推送时间` flow.

## 8. Observability and Audit

Record:

- Profile defaults created
- Onboarding invitation sent
- Onboarding started
- Focus topics saved
- Primary goal saved
- Onboarding completed
- Onboarding skipped
- Onboarding restarted through `完善偏好`
- Default-time strategy selected
- Custom-time strategy selected

## 9. Test Scope

Automated tests cover:

- Default profile creation.
- First link receives one onboarding invitation.
- Later links do not repeat the invitation.
- Three-question completion.
- Skip after invitation or during progress.
- `完善偏好` restarts after skip or completion.
- Topic numeric options, custom values, dedupe, length limit, and total limit.
- Invalid answers preserve the current step.
- Service reconstruction resumes progress.
- Existing preference commands work during onboarding.
- URL intake works during onboarding without changing progress.
- Default-time strategy updates preferences.
- Custom-time strategy starts the existing guided time-edit flow.
- Trace and Audit coverage.

Manual Feishu validation covers:

1. Use a dedicated test user or reset the local test profile.
2. Share a new WeChat article link.
3. Confirm immediate acknowledgement and one onboarding invitation.
4. Send `开始引导`.
5. Complete question 1 with `1 2 3 篮球`.
6. Complete question 2 with `2`.
7. Complete question 3 with `1`.
8. Confirm no repeated invitation after another shared link.
9. Send `完善偏好`, select custom time, and confirm entry into the existing
   time-edit flow.

## 10. Out of Scope

- Personalized ranking changes
- Classification changes based on self-reported topics
- Reply-mode onboarding question
- Automatic instant-news alerts
- Feishu native menu
- Rich interactive cards
- External-user onboarding hardening
