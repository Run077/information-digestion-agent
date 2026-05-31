# Information Digestion Agent V0.1 Design

## 1. Product Definition

### 1.1 Problem

Users frequently share useful content from social platforms to a private holding area such as WeChat File Transfer Assistant. The content may include AI knowledge, AI news, city recommendations, food recommendations, and life advice.

Most saved content is never reopened. The result is not only missed information, but also a growing sense of information debt:

- Important content may be forgotten.
- The user feels that there is always more to learn.
- Saving content creates anxiety instead of reducing it.

### 1.2 Product Positioning

The Information Digestion Agent helps users digest saved content and reduce information anxiety.

The user keeps one lightweight habit: send a link to a dedicated chat bot.

The Agent:

1. Receives and stores the content.
2. Parses the source as reliably as possible.
3. Judges content type, value, timeliness, and processing cost.
4. Routes content into an appropriate queue.
5. Delivers only the most worthwhile content at a suitable time.
6. Learns from lightweight user feedback.

The Agent manages the user's attention. It does not create a larger reading backlog.

### 1.3 Product Principles

- Saving content must remain effortless.
- Not every saved item deserves a second read.
- Proactive delivery must be restrained.
- Missing reliable source content must never be hidden by fabricated summaries.
- The user should know why content was classified and delivered.
- Every important behavior must be observable, auditable, and adjustable.

## 2. Release Strategy

| Version | Scope | Goal |
| --- | --- | --- |
| V0.1 internal self-use | Quick Awareness, Deep Learning, Low-value Archive, Pending Completion | Validate the smallest complete loop |
| V0.2 limited test | Improve parsing, classification, source citations, and personalized ranking | Invite 3-5 test users |
| V0.3 paid validation | Add Experience List, Cognitive Reflection, and confirmed long-term memory | Obtain up to 10 paying users |
| Later versions | Add more platforms, location data, weather, and richer recall | Iterate based on observed behavior |

V0.1 prioritizes learning and product validation over feature breadth.

## 3. V0.1 Scope

### 3.1 Supported Content Sources

V0.1 supports:

1. Xiaohongshu links
2. WeChat Official Account article links

Bilibili, YouTube, and other platforms are deferred.

### 3.2 Queue Types

| Queue | Typical Content | V0.1 Handling | Delivery |
| --- | --- | --- | --- |
| Quick Awareness | AI news, industry updates | Three-sentence summary and relevance explanation | Daily digest |
| Deep Learning | Tutorials, frameworks, methods | Extract key points and create 3-5 questions with answers and source citations | Daily learning session |
| Low-value Archive | Repetitive, generic, or expired content | Save quietly | No proactive delivery |
| Pending Completion | Content that cannot be understood reliably | Preserve original link and request optional user supplements | No proactive delivery |

Experience List and Cognitive Reflection queues are deferred to V0.3.

### 3.3 Reply Modes

The bot supports two switchable modes.

| Mode | Default Response After Link Submission |
| --- | --- |
| Quiet mode | A short confirmation only |
| Active mode | Classification, short summary, and suggested handling |

Quiet mode is the default.

The bot still interrupts in quiet mode when:

- Parsing fails and user input may help.
- Important information is highly time-sensitive.
- The same content was submitted before.
- Classification is unreliable.
- The content presents a clear risk.
- The user explicitly requests an immediate summary.

### 3.4 Lightweight Onboarding

The first-use flow asks only three questions:

1. What topics do you care about most?
2. What do you most want the Agent to help with?
3. Are the default digest and learning-session times suitable?

The Agent subsequently learns primarily from behavior.

## 4. Core User Flows

### 4.1 Intake and Routing

```mermaid
flowchart LR
    A["User sends a link"] --> B["Validate link and identify source"]
    B --> C["Parse content or run fallback flow"]
    C --> D["Assign confidence level"]
    D --> E["Classify content and assess value"]
    E --> F["Quick Awareness"]
    E --> G["Deep Learning"]
    E --> H["Low-value Archive"]
    E --> I["Pending Completion"]
```

### 4.2 Daily Quick Awareness Digest

The digest includes content submitted during the previous calendar day according to the user's timezone.

Default delivery time: `08:30`. The user may customize it.

```mermaid
flowchart LR
    A["Previous day's Quick Awareness items"] --> B["Merge duplicate information"]
    B --> C["Score value and timeliness"]
    C --> D["Deliver top 3 items"]
    C --> E["Archive low-value items"]
    C --> F["Defer high-value candidates once"]
```

Rules:

- Deliver at most three items.
- Merge duplicate reporting about the same event.
- Archive low-value items quietly.
- Allow a high-value non-selected item to participate in ranking once more the next day.
- Provide an optional "view all" action without framing archived items as unread debt.
- Do not send an empty digest.
- Immediately surface exceptionally time-sensitive information.

### 4.3 Daily Deep Learning Session

Default delivery time: `20:30`.

Each session contains exactly one Deep Learning item and three to five questions.

```mermaid
flowchart LR
    A["Reliable full-source content"] --> B["Deep Learning queue"]
    B --> C["Select the best item for tonight"]
    C --> D["Generate 3-5 questions"]
    D --> E["Verify answers and citations"]
    E --> F["Deliver at 20:30"]
    F --> G["User reveals answers one by one"]
    G --> H["Record progress and feedback"]
```

Each answer must cite the source content. External supplements must be clearly marked and linked.

Example:

```text
Tonight: spend 8 minutes digesting one saved item.

Question 1/4:
What is the difference between Prompt Engineering,
Context Engineering, and Harness Engineering?

[Reveal answer] [Skip tonight]
```

After revealing the answer:

```text
Answer:
Prompt Engineering addresses how to communicate with the model.
Context Engineering addresses what the model should see.
Harness Engineering addresses how the model can act reliably.

Source:
Original article, section "Three migrations in Agent engineering"

[Next question] [End session]
```

### 4.4 Value-driven Completion Flow

```mermaid
flowchart TB
    A["Source content is incomplete"] --> B["Estimate potential value from available metadata and user preference"]
    B --> C{"Worth asking the user for help?"}
    C -->|"High-value candidate"| D["Request screenshot, copied text, or description"]
    D --> E{"Did user supplement content?"}
    E -->|"Yes"| F["Reparse and route normally"]
    E -->|"No"| G["Pending Completion queue"]
    C -->|"Ordinary candidate"| H["Archive quietly"]
```

## 5. Content Reliability Rules

| Level | Condition | Allowed Actions |
| --- | --- | --- |
| A: full source | Full article text or complete transcript is available | Classification, summary, Deep Learning questions |
| B: partial source | Partial text, introduction, or partial transcript is available | Classification and cautious short summary; possibly Quick Awareness |
| C: title or cover only | Main content cannot be confirmed | Save link and optionally request completion; no definite summary |
| D: unavailable | Link expired or inaccessible | Pending Completion |

Only A-level content may directly enter the Deep Learning queue.

Additional rules:

- Access to a link does not imply understanding of its content.
- Video titles and covers are insufficient for definite content summaries.
- Public reposts, subtitles, and search results must be marked as secondary sources.
- If content reliability is insufficient, the Agent must say so.

## 6. Harness Architecture

```mermaid
flowchart TB
    U["User / External Trigger<br/>Submit Xiaohongshu or WeChat article link"] --> CA["Channel Adapter<br/>V0.1: Feishu custom app bot"]

    CA --> IN["Task Intake<br/>User identity / Link validation / Platform detection / Immediate intent"]

    IN --> L["Lifecycle Orchestration<br/>Receive -> Parse -> Fallback -> Verify confidence -> Score -> Route -> Queue -> Deliver -> Learn"]

    L --> C["Context<br/>Onboarding profile / Topics / Reply mode / Delivery times / Current task / Recent feedback"]

    C <--> M["Memory<br/>Content records / Sources / Queue state / Learning progress / Preferences / Delivery history"]

    C --> B["LLM / Agent Brain<br/>Classify / Score value / Summarize / Generate questions / Rank / Compose replies"]

    B --> T["Tooling<br/>Xiaohongshu parser / WeChat article parser / Public search / OCR / Message delivery / Scheduler"]

    T --> G["Pre-action Governance<br/>Source labels / Confidence levels / Privacy filtering / Tool allowlist / No unsupported claims"]

    G --> E["Execution<br/>Parser services / Database / Job queue / Scheduler / Isolated runtime"]

    E --> A["Real-world Actions<br/>Save / Route / Daily digest / Learning session / Request completion"]

    A --> O["Observability<br/>Parse success / Confidence / Classification corrections / Open rate / Completion rate / Cost / Latency"]

    O --> V["Verification<br/>Summary fidelity / Answer citations / Queue rules / Quantity caps / Delivery timing / Fallback behavior"]

    O --> AU["Audit<br/>Original link / Source / Classification reasoning / Delivery history / Feedback / Strategy changes"]

    AU --> GC["Governance Loop<br/>Delete content / Correct routing / Adjust source rules / Handle anomalies / Minimize data"]

    V --> F["Feedback<br/>Useful / Not useful / Skip / Not interested / Correct category / Supplement content / Reveal answer"]

    F --> L

    V --> EV["Evolution<br/>Improve parsing / Classification / Value score / Question quality / Ranking / Delivery rhythm / Remove excess rules"]
    GC --> EV
    EV --> L
```

### 6.1 Harness Layer Responsibilities

| Harness Layer | V0.1 Responsibility |
| --- | --- |
| User / External Trigger | Receive shared links and user commands |
| Channel Adapter | Normalize input and output across Feishu and possible later channels |
| Task Intake | Validate link, identify source, detect immediate user intent |
| Lifecycle Orchestration | Drive parsing, fallback, scoring, routing, delivery, and feedback loops |
| Context | Assemble the minimum relevant information for each task |
| Memory | Store content, status, user settings, behavior, and learning progress |
| Agent Brain | Apply classification, scoring, summarization, and question generation |
| Tooling | Offer explicit parsers, search, OCR, scheduler, and delivery capabilities |
| Pre-action Governance | Enforce confidence, privacy, source, and tool-use policies |
| Execution | Run jobs reliably and isolate risky processing |
| Real-world Actions | Persist data and send user-facing messages |
| Observability | Capture operational and product signals |
| Verification | Confirm content fidelity and product-rule compliance |
| Audit | Preserve explainable records for user trust and debugging |
| Governance Loop | Apply deletion, corrections, and policy updates |
| Feedback | Learn from explicit and implicit user responses |
| Evolution | Improve or simplify the Harness based on evidence |

## 7. Channel Strategy

The V0.1 internal self-use channel is a Feishu custom application bot. The later external-user channel remains intentionally undecided.

Candidate channels:

- Personal WeChat bot
- WeCom application or customer-service channel
- WeChat Official Account
- Mini Program with subscription messages
- Feishu store application

The architecture uses a Channel Adapter so the Harness core does not depend on one channel.

The channel research must compare:

- Similarity to the user's existing share habit
- Support for proactive delivery at `08:30` and `20:30`
- Support for interactive questions and settings
- Platform compliance and account risk
- Development and maintenance cost
- Ability to support up to 10 paying users
- Cost of migrating to a different channel later

## 8. Observability and Evaluation

### 8.1 Internal Self-use Validation

Run V0.1 for 14 days.

| Metric | Initial Target |
| --- | ---: |
| Submitted items | At least 30 |
| Reliable parsing rate | At least 70% |
| Manual category correction rate | No more than 20% |
| Daily digest view rate | At least 60% |
| Learning-session open rate | At least 40% |
| Learning-session completion rate | At least 25% |
| Subjective information anxiety | Lower than baseline |
| Subjective sense of missing valuable information | Lower than baseline |

The product is not trying to maximize reading volume. It is trying to build trust:

> Important content will not disappear merely because the user did not open it immediately.

### 8.2 Trace Requirements

Every task should preserve:

- Original link
- Source platform
- Parse attempts and selected source text
- Confidence level
- Classification and reason
- Value and timeliness scores
- Queue transitions
- Summary and generated questions
- Citation checks
- Delivery events
- User feedback
- Cost and latency

## 9. Deferred Features

### 9.1 Experience List

Planned for V0.3:

- Default weekly delivery: Thursday `19:30`, customizable
- Up to five saved restaurants, exhibitions, family activities, or city destinations
- Optional future enrichment with location, weather, and opening status

### 9.2 Cognitive Reflection

Planned for V0.3:

- Default weekly review: Sunday `20:00`, customizable
- Up to three saved ideas or pieces of life advice
- Agent creates candidate memories
- User confirmation is required before a candidate enters formal long-term memory
- Confirmed memories may be recalled conservatively in relevant contexts

## 10. Open Decisions

The following decisions intentionally remain open:

1. Which official external-user WeChat channel should be used for later paid validation?
2. Which parsing implementation provides a reliable and compliant path for Xiaohongshu?
3. Which parsing implementation provides a reliable and compliant path for WeChat Official Account articles?
4. How should source-text citation granularity be represented in user-facing answers?
5. Which storage, scheduler, and model stack should be selected for implementation?
