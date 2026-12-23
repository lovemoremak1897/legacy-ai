# LEGACY Intelligence Core — Upgrade Package

## What changed

- Replaced the single-provider-only AI call path with a provider-agnostic gateway.
- Added adapters for OpenAI Responses API, OpenAI-compatible chat completions (Moonshot/Kimi and DeepSeek), Anthropic Messages and Google Gemini generateContent.
- Added task-aware provider ordering for general, reasoning, coding, creative, business and fast tasks.
- Added bounded provider fallback, timeouts, configurable model IDs and output limits.
- Added optional independent second-provider critique on NEXUS AI requests.
- Added provider readiness/model catalogue endpoints that never expose credentials.
- Added call telemetry for provider, model, task, latency, token counts, fallback and failures. Costs are deliberately not estimated without verified model pricing.
- Preserved `ask_legacy(message, memories)` for existing LEGACY callers, so existing chat integrations continue using the new gateway.
- Added CI coverage for the intelligence module and its telemetry table.
- Removed local runtime databases, local Vosk model assets, Python bytecode and `test_env.env` from this delivery package. Added ignore rules and a safe `.env.example`.

## New protected API endpoints

All endpoints use the existing NEXUS API key header `X-NEXUS-API-Key`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/nexus/ai/status` | Provider readiness, without secrets |
| GET | `/api/v1/nexus/ai/models` | Configured provider/model list |
| GET | `/api/v1/nexus/ai/metrics` | Observed call and token metrics |
| POST | `/api/v1/nexus/ai/complete` | Routed completion with optional independent review |

Request example:

```json
{
  "prompt": "Prepare a commercial refrigeration maintenance contract sales plan.",
  "task": "business",
  "max_tokens": 1400,
  "verify": true
}
```

## Deployment configuration

1. In Render, open the existing `legacy-ai-1` service and its Environment page.
2. Keep the existing `DATABASE_URL`, `NEXUS_API_KEY` and `NEXUS_OWNER_API_KEY` values unchanged.
3. Add one or more provider API keys and model IDs from `.env.example`. The supplied defaults were checked against provider documentation on 23 December 2026; verify your account entitlements and API access before relying on them. Model IDs remain configurable: GPT-6.3 Astra, Claude Sonnet 5.6, Gemini 3.8 Flash, Kimi K3.1 Pro and DeepSeek Flash.
4. Deploy the reviewed code to the existing production service only after the PR and CI checks pass.
5. Test `/api/v1/nexus/ai/status`, then call `/api/v1/nexus/ai/complete` with a low token limit. Verify fallback by temporarily using a test-only invalid key in a non-production environment.
6. Confirm `nexus_model_calls` is created and `/api/v1/nexus/ai/metrics` reports the test call.

## Safety and operating limits

- No key is returned by API endpoints. Never put provider keys in browser code, GitHub, ZIPs, prompts or logs.
- Existing NEXUS approval gates remain in place. The intelligence gateway only generates and reviews text; it does not send messages, publish posts, spend money or perform irreversible actions.
- An `approved` content status remains a recorded decision, not a publish operation.
- Optional second-model review is a critique, not proof. Human review remains required for high-impact decisions and external communications.
- Cost totals are not displayed until a verified model-price catalogue and currency rules are implemented.
- Provider availability, entitlements, model identifiers and account billing must be checked with live provider requests after deployment.

## Verification performed on this package

- Focused intelligence tests: passed.
- Full intended test suite: 18 passed using a temporary SQLite test database (`DATABASE_URL=sqlite://`).
- Pytest is configured to run the canonical `tests/` suite and avoid collecting duplicate legacy tests and local smoke-test scripts.
- Python compilation and live provider calls must be re-run in CI and after deployment.
- Production deployment and live provider calls: not performed.


## Official provider model references checked 23 December 2026

- OpenAI: https://developers.openai.com/api/docs/models
- Anthropic: https://platform.claude.com/docs/en/models/overview
- Google Gemini: https://docs.cloud.google.com/gemini/platform/models/model-versions
- Moonshot/Kimi: https://platform.kimi.ai/docs/models
- DeepSeek: https://api-docs.deepseek.com/quick_start/pricing/

Provider model availability, regional access, API compatibility and billing can change. Keep model IDs configurable and confirm a successful live request for each provider before enabling it in production.
