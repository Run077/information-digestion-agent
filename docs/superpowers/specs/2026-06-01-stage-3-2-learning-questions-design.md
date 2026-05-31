# Information Digestion Agent Stage 3.2 Learning Questions Design

## 1. Goal

Generate and store verified learning questions for reliable Deep Learning
content. Preserve quiet collection behavior while adding an explicit
`查看学习题` command for manual Feishu validation.

## 2. Scope

Stage 3.2 includes:

- A replaceable Question Generator boundary.
- A deterministic local Mock Question Generator.
- A `learning_questions` table.
- Citation verification against parsed source text.
- Trace and Audit records for generation success and fallback.
- A `查看学习题` command that previews the latest verified question set.

Stage 3.2 does not include:

- External LLM credentials.
- Scheduled `20:30` delivery.
- Interactive card buttons or reveal-answer state.
- Personalized question difficulty.

## 3. Harness Flow

```mermaid
flowchart LR
    A["A-level content enters Deep Learning"] --> B["Question Generator"]
    B --> C["Generate 3-5 questions"]
    C --> D["Question Verifier"]
    D -->|"Valid question"| E["Store Learning Question"]
    D -->|"Invalid question"| F["Discard and trace rejection"]
    E --> G{"At least 3 valid questions?"}
    G -->|"Yes"| H["Mark question set ready"]
    G -->|"No"| I["Discard partial set and trace fallback"]
    J["User sends 查看学习题"] --> K["Read latest ready set"]
    K --> L["Return text preview in Feishu"]
```

## 4. Data Model

`learning_questions` stores:

| Field | Meaning |
| --- | --- |
| `content_id` | Deep Learning content record |
| `position` | Stable display order |
| `question` | Learning prompt |
| `answer` | Answer derived from source evidence |
| `citation_text` | Verbatim source excerpt |
| `citation_start` | Start position in parsed source text |
| `citation_end` | End position in parsed source text |
| `verification_status` | `verified` for user-visible questions |

## 5. Governance Rules

- Only `A`-level `deep_learning` content may generate questions.
- A user-visible set must contain between three and five verified questions.
- Question, answer, and citation text must not be empty.
- Citation text must exist verbatim in parsed source text.
- Stored citation positions must match the parsed source text.
- Invalid candidates are discarded and traced.
- If fewer than three candidates survive verification, no partial set is shown.
- Generator errors never block content intake.

## 6. Mock Generator

The first generator selects three distinct source-text excerpts and creates
simple comprehension questions. Its purpose is Harness validation rather than
pedagogical quality. A later OpenAI-compatible provider will replace generation
without changing storage, verification, or preview behavior.

## 7. Verification

Automated tests cover:

- Valid A-level Deep Learning content stores three verified questions.
- Non-A-level and non-Deep-Learning content are not processed.
- Fabricated citations are rejected.
- Fewer than three valid questions yield no partial stored set.
- Generator exceptions preserve content intake and leave fallback traces.
- `查看学习题` previews the latest verified question set.
