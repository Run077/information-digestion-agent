# Information Digestion Agent Iteration Backlog

## 1. Purpose

This document is the project's durable iteration memory.

Use it when planning the next development cycle, reviewing deferred ideas, or
deciding whether the product is ready for external users. Update item status,
priority, evidence, and acceptance criteria as the product evolves.

Status values:

- `NEXT`: recommended for the next development cycle
- `PLANNED`: intentionally retained for a later version
- `DEFERRED`: useful idea without a committed release
- `OPS`: operational follow-up
- `DONE`: completed and retained here for historical context

Priority values:

- `P0`: blocks safe continued use
- `P1`: required for the V0.1 self-use loop
- `P2`: valuable after the core loop works
- `P3`: later product expansion

## 2. Current Baseline

As of `2026-06-02`, the following path is implemented and verified with real
Feishu and DeepSeek traffic:

```text
Feishu link submission
-> immediate acknowledgement
-> source parsing
-> A/B/C/D reliability level
-> DeepSeek semantic classification
-> verified queue routing
-> DeepSeek learning-question generation
-> citation_id evidence recovery
-> citation verification
-> stored learning questions
-> 查看学习题 preview
```

Supported source parsers:

- WeChat Official Account articles: public HTML extraction
- Xiaohongshu: public-page best effort with honest fallback

## 3. Recommended Next Cycle

| ID | Status | Priority | Feature | Harness Layer | Why It Matters | Acceptance Criteria |
| --- | --- | --- | --- | --- | --- | --- |
| MVP-01 | `DONE` | `P1` | Persist background processing as durable Jobs | Lifecycle / Execution | Link intake now creates a durable `process_link` Job; a separate Worker performs parsing and model work. | Implemented on `2026-06-02`: bounded retry, stale-lock recovery, Trace, and Audit. |
| MVP-02 | `DONE` | `P1` | Daily Deep Learning delivery at `20:30` | Lifecycle / Real-world Action | Worker-side scheduling now creates one nightly delivery Job per user and proactively sends question `1/N`. | Implemented on `2026-06-02`: fixed `Asia/Shanghai` schedule, Delivery history, daily dedupe, active-session reuse, internal `测试晚间推送`, Trace, and Audit. |
| MVP-03 | `DONE` | `P1` | Reveal answers one by one | Channel Adapter / Feedback | The text-command active-recall session now shows one question at a time and requires explicit answer reveal. | Implemented on `2026-06-02`: `开始学习`, `查看答案`, `下一题`, `结束学习`, `今晚跳过`, persisted progress, Trace, and Audit. |
| MVP-04 | `DONE` | `P1` | Quick Awareness digest at default `08:30` | Lifecycle / Ranking / Real-world Action | Worker-side scheduling now delivers the previous day's top three reliable Quick Awareness items ranked by timeliness and value. | Implemented on `2026-06-02`: fixed `Asia/Shanghai` window, maximum three items, empty-queue silence, daily dedupe, internal `测试快速知晓简报`, Delivery, Trace, and Audit. |
| MVP-05 | `DONE` | `P1` | User settings and reply modes | Context / Memory | User preferences now persist quiet or active mode, custom digest and learning times, fixed timezone, and the instant-news preference. Active mode sends a queue label and grounded summary after background processing. | Implemented and verified with real Feishu traffic on `2026-06-02`: direct and guided settings commands, persisted guided state, per-user Scheduler times, restrained completion summaries, Trace, Audit, and automated tests. |
| MVP-06 | `DONE` | `P1` | Three-question onboarding | Context / Memory | A non-blocking, one-time invitation now follows the first shared link. The persisted three-question flow records focus topics, one primary goal, and default or custom delivery-time strategy. | Implemented and verified with real Feishu traffic on `2026-06-03`: independent `user_profiles`, one-time invitation, skip and restart commands, complete preset-label parsing, existing time-edit reuse, no repeated invitation after later links, Trace, Audit, and automated tests. |
| MVP-07 | `DONE` | `P1` | Feedback capture | Feedback / Evolution | Feedback events are now captured for Quick Awareness and Deep Learning deliveries without changing ranking or model behavior. | Implemented and verified with real Feishu traffic on `2026-06-03`: `feedback_events`, 7-day Delivery attribution, numbered feedback, out-of-range handling, category-correction flow, Trace, Audit, and automated tests. |

## 4. Deferred V0.1 Enhancements

These are useful but should not interrupt completion of the smallest self-use
loop.

| ID | Status | Priority | Feature | Harness Layer | Trigger to Revisit |
| --- | --- | --- | --- | --- | --- |
| V01-01 | `DEFERRED` | `P2` | `查看整理状态` command | Observability / Channel Adapter | Add after durable background Jobs exist. |
| V01-02 | `DEFERRED` | `P2` | Completion notification after background processing | Real-world Action | Revisit if users frequently ask whether整理 is finished; keep notifications restrained. |
| V01-03 | `DEFERRED` | `P2` | Feishu bot menu for common commands | Channel Adapter / UX | Feasible through Feishu's native bot customized menu for application bots. Prefer the `发送文字消息` action first so clicks reuse existing text commands. Revisit after the core V0.1 loop is complete. |
| V01-04 | `DEFERRED` | `P2` | Value-driven supplement flow for incomplete content | Governance / Feedback | Request screenshot or copied text only for high-value `C/D` candidates. |
| V01-05 | `DEFERRED` | `P2` | Supplement ingestion and reparse | Tooling / Lifecycle | Add with `V01-04`; store copied text, screenshot OCR, and re-routing result. |
| V01-06 | `DEFERRED` | `P2` | Duplicate-event merge for Quick Awareness | Ranking / Verification | Add with daily digest to prevent repeated reporting from occupying multiple slots. |
| V01-07 | `DEFERRED` | `P2` | High-value digest candidate defer-once rule | Ranking / Lifecycle | Add with daily digest. |
| V01-08 | `DEFERRED` | `P2` | Extremely time-sensitive immediate alert | Governance / Real-world Action | Add only after notification thresholds can be tuned from real data. |
| V01-09 | `DEFERRED` | `P2` | Delete content and correct queue classification | Governance Loop | Add before external testers are invited. |
| V01-10 | `DEFERRED` | `P2` | Parse latency and model-cost metrics | Observability | Add during 14-day self-use validation. |
| V01-11 | `DEFERRED` | `P2` | Better user-facing evidence granularity | Verification / UX | Revisit after observing whether shortened evidence chunks are understandable. |
| V01-12 | `DEFERRED` | `P2` | Compare `deepseek-v4-flash` and `deepseek-v4-pro` quality | Evolution | Run after collecting a stable real-content evaluation set. |
| V01-13 | `DEFERRED` | `P2` | Interactive Feishu learning cards | Channel Adapter / Feedback | Upgrade question reveal, next-question, end, and skip actions from text commands to card buttons after the bot menu improvement. |

## 5. V0.2 Limited-Test Backlog

Goal: invite `3-5` external testers after the self-use loop is stable.

| ID | Status | Priority | Feature | Harness Layer | Acceptance Direction |
| --- | --- | --- | --- | --- | --- |
| V02-01 | `PLANNED` | `P2` | Improve Xiaohongshu parsing reliability | Tooling / Verification | Compare compliant public-page extraction, user supplements, and OCR. Never claim unsupported understanding. |
| V02-02 | `PLANNED` | `P2` | Improve WeChat article parser resilience | Tooling | Handle public-page variations and record parser-version effectiveness. |
| V02-03 | `PLANNED` | `P2` | Add Bilibili source support | Tooling | Extract public metadata and transcript when legally and technically available. |
| V02-04 | `PLANNED` | `P2` | Add YouTube source support | Tooling | Extract metadata and transcript with source labeling. |
| V02-05 | `PLANNED` | `P2` | Personalized ranking | Context / Memory / Ranking | Use user topics, feedback, and delivery behavior to rank items conservatively. |
| V02-06 | `PLANNED` | `P2` | External-user channel research and selection | Channel Strategy / Governance | Compare WeCom, Official Account, Mini Program, and Feishu options for compliance, proactive delivery, onboarding, and cost. |
| V02-07 | `PLANNED` | `P2` | Multi-user isolation | Governance / Memory | Ensure content, settings, jobs, delivery, and deletion are scoped per user. |
| V02-08 | `PLANNED` | `P2` | Data deletion and export | Governance Loop | Allow users to remove stored content and inspect retained data. |

## 6. V0.3 Paid-Validation Backlog

Goal: test willingness to pay with up to `10` users.

| ID | Status | Priority | Feature | Harness Layer | Initial Product Rule |
| --- | --- | --- | --- | --- | --- |
| V03-01 | `PLANNED` | `P3` | Experience List queue | Lifecycle / Context | Recommend up to five saved restaurants, exhibitions, family activities, or city destinations each Thursday at `19:30`; customizable. |
| V03-02 | `PLANNED` | `P3` | Location, weather, and opening-status enrichment | Tooling | Enrich Experience List items only when useful and reliably sourced. |
| V03-03 | `PLANNED` | `P3` | Cognitive Reflection queue | Memory / Lifecycle | Send a weekly reflection each Sunday at `20:00`; customizable. |
| V03-04 | `PLANNED` | `P3` | Candidate long-term memories | Memory / Governance | Add high-value ideas as candidates; require user confirmation before formal memory. |
| V03-05 | `PLANNED` | `P3` | Conservative memory recall | Context / Governance | Remind users of confirmed memories only in relevant future scenarios. |
| V03-06 | `PLANNED` | `P3` | Paid-user onboarding and entitlement | Business System / Governance | Support a compliant external channel and a simple paid-validation workflow. |

## 7. Technical Evolution Backlog

| ID | Status | Priority | Item | Why It Is Deferred | Trigger to Revisit |
| --- | --- | --- | --- | --- | --- |
| TECH-01 | `PLANNED` | `P2` | PostgreSQL and Alembic migrations | SQLite local migration is sufficient for self-use, but not for external testing. | Before inviting external testers. |
| TECH-02 | `DONE` | `P2` | Durable scheduler for nightly learning and Quick Awareness | Worker scans now enqueue fixed-time `20:30` learning and `08:30` digest Jobs with per-user daily dedupe. | Extend when user-configurable schedules are implemented. |
| TECH-03 | `DONE` | `P2` | Delivery model and history table | Delivery history now supports nightly Deep Learning pushes and feedback attribution. | Extend fields only when Quick Awareness requires them. |
| TECH-04 | `DONE` | `P2` | User preference and profile tables | Feishu sender ID remains the V0.1 user identity. Preferences persist mode and delivery settings; profiles persist onboarding progress, focus topics, and one primary goal. | Extend identity and profile governance during external-test hardening. |
| TECH-05 | `PLANNED` | `P2` | Structured cost and latency telemetry | Needed to compare models and control spend. | Add during 14-day validation. |
| TECH-06 | `DEFERRED` | `P3` | OCR tooling | Useful for screenshot supplements. | Add with incomplete-content supplement flow. |
| TECH-07 | `DEFERRED` | `P3` | Public search tooling | Useful for cautious enrichment, but increases source-governance complexity. | Add only after source labels and verification rules are extended. |
| TECH-08 | `DEFERRED` | `P3` | Vector database | Not needed for V0.1. | Revisit when confirmed long-term memory recall requires semantic retrieval. |
| TECH-09 | `DEFERRED` | `P3` | Knowledge graph | Not needed for initial validation. | Revisit only if observed use cases justify relationship-heavy retrieval. |

## 8. Operational Follow-ups

| ID | Status | Priority | Item | Reason |
| --- | --- | --- | --- | --- |
| OPS-01 | `OPS` | `P0` | Rotate the Feishu App Secret and update local `.env` | The previous secret appeared in a screenshot. Do not paste the replacement into chat or commit it. |
| OPS-02 | `OPS` | `P1` | Prepare at least 10 real sample links | Include Xiaohongshu image posts, Xiaohongshu videos, readable WeChat articles, and inaccessible links. |
| OPS-03 | `OPS` | `P1` | Run a 14-day self-use validation | Track submitted items, parse success, classification correction, digest usage, learning usage, failure types, model latency, cost, anxiety, and sense of missed value. |
| OPS-04 | `OPS` | `P2` | Configure Git author identity | Local commits currently use automatically inferred author metadata. |

## 9. Explicitly Out of Scope for Now

Do not start these before evidence justifies them:

- Personal WeChat automation bots for paying users
- Multi-agent orchestration
- Multi-user collaboration
- Vector databases
- Knowledge graphs
- Large-scale billing systems
- Rich web or Mini Program UI before the Feishu V0.1 loop is validated

## 10. Backlog Maintenance Rules

At the start of each iteration:

1. Read this document before proposing new scope.
2. Select no more than one coherent milestone.
3. Move chosen items to `NEXT`.
4. Preserve deferred items unless evidence invalidates them.
5. Record newly discovered product gaps immediately.
6. Update acceptance criteria when real usage changes understanding.
7. Prefer removing unnecessary Harness controls when evidence shows they no longer help.
