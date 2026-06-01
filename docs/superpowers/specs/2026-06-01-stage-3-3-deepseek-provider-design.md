# Information Digestion Agent Stage 3.3 DeepSeek Provider Design

## 1. Goal

Replace deterministic Mock intelligence with an optional real DeepSeek
OpenAI-compatible Provider while preserving the verified Harness boundaries:

```text
Provider -> JSON Parser -> Verifier -> Orchestration
```

Mock remains available for local development. Production-like validation uses
DeepSeek explicitly and never silently falls back to Mock output.

## 2. Configuration

Local `.env` values:

```text
BRAIN_PROVIDER=deepseek
DEEPSEEK_API_KEY=replace_with_your_local_secret
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
```

`DEEPSEEK_MODEL` is configurable so quality comparisons may use
`deepseek-v4-pro` without code changes.

## 3. Harness Flow

```mermaid
flowchart LR
    A["Parsed A/B content"] --> B["Provider Factory"]
    B -->|"mock"| C["Mock Provider"]
    B -->|"deepseek"| D["DeepSeek Provider"]
    D --> E["JSON Output"]
    E --> F["Schema Parser"]
    F --> G["Existing Classification Verifier"]
    G -->|"Pass"| H["Persist decision"]
    G -->|"Reject or fail"| I["Conservative fallback"]
    H --> J["DeepSeek Question Generator"]
    J --> K["JSON Output"]
    K --> L["Citation Locator"]
    L --> M["Existing Citation Verifier"]
    M -->|"Pass"| N["Store 3-5 questions"]
    M -->|"Insufficient valid questions"| O["No partial set"]
```

## 4. Governance

- Secrets exist only in local environment configuration.
- Trace and Audit record Provider name, model, latency, and safe error details.
- Classification failure keeps the conservative confidence-based queue.
- Question-generation failure keeps Deep Learning content but stores no partial
  visible set.
- Real Provider failure never silently produces Mock results.
- Question citations are located by the Harness from verbatim citation text.
- Existing classification and citation verification remain authoritative.

## 5. Scope

Stage 3.3 includes:

- Configurable `mock` or `deepseek` Provider selection.
- DeepSeek OpenAI-compatible classification calls.
- DeepSeek OpenAI-compatible learning-question calls.
- JSON parsing and schema validation.
- Citation location in parsed source text.
- Timeout and safe error handling.
- Tests with local fake HTTP responses.

Stage 3.3 does not include:

- Scheduled delivery.
- Interactive card buttons.
- Automatic model benchmarking.
- Silent Provider failover.
