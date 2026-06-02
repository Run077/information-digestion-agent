# Stepwise Learning Session Design

## 1. Goal

Turn verified learning questions into an active-recall session. Show one
question at a time and reveal the answer only after an explicit user command.

## 2. Commands

| Command | Behavior |
| --- | --- |
| `开始学习` | Start or resume the latest eligible Deep Learning session |
| `查看答案` | Reveal the answer and verified evidence for the current question |
| `下一题` | Move to the next question after the current answer is revealed |
| `结束学习` | End the current session and preserve progress |
| `今晚跳过` | Skip the current session for tonight |

## 3. Flow

```mermaid
flowchart LR
    A["开始学习"] --> B["Select latest eligible question set"]
    B --> C["Create or resume Learning Session"]
    C --> D["Show current question only"]
    D --> E["查看答案"]
    E --> F["Show reference answer and verified evidence"]
    F --> G["下一题"]
    G -->|"More questions"| D
    G -->|"Last question completed"| H["Mark session completed"]
    D --> I["结束学习"]
    D --> J["今晚跳过"]
```

## 4. Data Model

`learning_sessions` stores:

| Field | Meaning |
| --- | --- |
| `user_id` | Channel user identity |
| `content_id` | Selected Deep Learning content |
| `status` | `active`, `completed`, `ended`, or `skipped` |
| `current_position` | One-based current question position |
| `answer_revealed` | Whether the current answer has been shown |
| `started_at` | Session start time |
| `completed_at` | Optional terminal time |
| `updated_at` | Latest interaction time |

## 5. Governance Rules

- A session uses only verified stored questions.
- At least three verified questions are required.
- `查看答案` never returns an answer before a session exists.
- `下一题` requires the current answer to be revealed first.
- Each user has at most one active session.
- Completed, ended, and skipped sessions remain auditable.
- Text commands are the V0.1 interaction format. Feishu cards remain deferred.

## 6. Future Scheduler Boundary

The later `20:30` delivery Job will call the same session-start service and send
the first question. Manual `开始学习` is the current acceptance path.
