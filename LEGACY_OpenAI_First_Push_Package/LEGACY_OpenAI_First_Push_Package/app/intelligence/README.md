# LEGACY Intelligence Core (OpenAI-first)

The current release uses OpenAI Responses API only. Other providers are intentionally not enabled in this phase; the interface remains isolated so they can be introduced later after separate compatibility and reliability testing.

## Required configuration

- `OPENAI_API_KEY`: API credential. Store it in Render environment settings, never in Git.
- `OPENAI_MODEL`: primary model ID. Current deployment choice: `gpt-6.2-sol`.
- `OPENAI_REVIEW_MODEL`: optional distinct model ID used for second-model review. Leave blank until confirmed available to the API account. A review is not an external fact check and does not guarantee correctness.

See `.env.example` for timeout, retry, circuit-breaker and context limits.

## Reliability behavior

- Retries only transient connection/time-out, HTTP 429 and HTTP 5xx failures, with bounded exponential backoff and jitter.
- Does not retry ordinary client errors.
- Opens a process-local circuit breaker after repeated failed calls. The breaker is per application process; it is not a distributed coordination mechanism.
- Bounds prompt length, memory count, memory item size and output tokens.
- Uses Responses API with `store: false`.
- Does not expose provider error bodies or credentials to API clients.
- Emits model, latency, token usage and outcome telemetry through NEXUS model-call records. Cost is not estimated without a verified price table.

## Verification and execution safety

`verify=true` requests a critical review only when `OPENAI_REVIEW_MODEL` is set to a model ID different from the primary. Otherwise the API explicitly reports verification as unavailable. A second-model review is a quality-control aid, not proof that claims are true. External actions remain subject to existing NEXUS approval gates. A generated draft, approval, or plan must never be reported as a sent message, published post, or completed business action.

## Release checks

Run `python -m compileall -q app` and `python -m pytest -q tests app/nexus/tests`. CI additionally imports the app and checks the PostgreSQL schema. No live API call is made in CI; verify API connectivity in staging before production deployment.
