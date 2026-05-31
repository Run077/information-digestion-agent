# Information Digestion Agent Stage 3 Agent Brain Design

## 1. Goal

Add the smallest replaceable Agent Brain loop after reliable source parsing:

```text
Provider -> Classifier -> Verifier -> Orchestration
```

The first provider is deterministic and local. It lets the Harness validate
structured decisions, policy enforcement, traceability, and graceful fallback
before any external model credentials are introduced.

## 2. Scope

Stage 3.1 includes:

- An OpenAI-compatible provider boundary.
- A deterministic Mock Provider for local validation.
- Structured classification output.
- A context builder that exposes only the minimum relevant source evidence.
- Verification before a classification can change queue routing.
- Trace and audit records for successful, rejected, and failed classifications.
- Conservative fallback when classification is unavailable.

Stage 3.1 does not include:

- External LLM credentials or network calls.
- Learning-question generation.
- Scheduled digest or learning-session delivery.
- User profiles, onboarding, or card interactions.

## 3. Structured Decision

The Agent Brain returns:

| Field | Meaning |
| --- | --- |
| `queue_type` | `quick_awareness`, `deep_learning`, or `low_value_archive` |
| `content_type` | A concise semantic category such as `tutorial` or `news` |
| `value_score` | Integer from 0 to 100 |
| `timeliness_score` | Integer from 0 to 100 |
| `summary` | Restrained short summary based on source evidence |
| `classification_reason` | Explainable reason for the queue decision |

## 4. Harness Flow

```mermaid
flowchart LR
    A["Parsed A/B content"] --> B["Context Builder"]
    B --> C["Mock Provider"]
    C --> D["Structured Classification"]
    D --> E["Verifier"]
    E -->|"Pass"| F["Persist scores, summary, and semantic queue"]
    E -->|"Reject or fail"| G["Keep conservative confidence-based queue"]
    F --> H["Trace and Audit"]
    G --> H
```

## 5. Governance Rules

- Only `A`-level source content may enter `deep_learning`.
- `C/D`-level content must not receive a definite summary.
- Queue values must be drawn from the allowlist.
- Scores must be integers between `0` and `100`.
- Classification reasons must not be empty.
- A Provider or verification failure must not lose the saved content.
- The orchestration layer consumes only verified decisions.

## 6. Mock Provider Behavior

The Mock Provider intentionally uses simple, observable rules:

- Tutorial, framework, method, and learning keywords route to `deep_learning`.
- News, release, update, and announcement keywords route to `quick_awareness`.
- Generic or low-signal source text routes to `low_value_archive`.

The Mock Provider is not treated as product intelligence. It is a test double
for the Harness boundary and will later be replaced by a configurable
OpenAI-compatible provider.

## 7. Verification

Automated tests cover:

- Tutorial content is accepted into `deep_learning`.
- News content is accepted into `quick_awareness`.
- B-level content is prevented from entering `deep_learning`.
- Invalid Provider scores and missing reasons are rejected.
- Provider exceptions keep the original conservative queue.
- Successful and failed decisions leave Trace and Audit evidence.

Real Feishu verification uses a WeChat Official Account article because it
provides A-level source text.
