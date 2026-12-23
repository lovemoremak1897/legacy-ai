# LEGACY Intelligence Core

The gateway supports OpenAI-compatible chat-completions providers (OpenAI, Moonshot/Kimi and DeepSeek), Anthropic Messages, and Google Gemini generateContent. It uses environment-configured model IDs so provider model changes do not require code changes.

## Configuration

Set at least one provider key in the deployment environment. See the root `.env.example` for all supported variables. Never commit `.env`, `test_env.env`, credentials, database files or runtime data.

## API

All endpoints below are protected by the existing `NEXUS_API_KEY` header (`X-NEXUS-API-Key`).

- `GET /api/v1/nexus/ai/status` — readiness and configured provider names; never returns keys.
- `GET /api/v1/nexus/ai/models` — provider/model catalogue.
- `GET /api/v1/nexus/ai/metrics` — observed calls, latency, success/failure, fallback and token totals; no invented cost estimates.
- `GET /api/v1/nexus/ai/metrics` — observed calls, latency, success/failure, fallback and token totals; no invented cost estimates.
- `POST /api/v1/nexus/ai/complete` — task-aware generation and fallback. Optional `X-NEXUS-API-Key` is required as for all NEXUS routes.

Set `"verify": true` in the request body to ask a second configured provider for an independent critique. This is a review aid, not a guarantee of factual correctness. It adds latency and provider usage.

Set `"verify": true` in the request body to ask a second configured provider for an independent critique. This is a review aid, not a guarantee of factual correctness. It adds latency and provider usage.

Example body:

```json
{"prompt":"Create a practical maintenance-contract sales plan.","task":"business","max_tokens":1200,"verify":false}
```

Supported tasks: `general`, `reasoning`, `coding`, `creative`, `business`, `fast`. Routing uses a deterministic preference order and falls back to the next configured provider on errors. A preferred provider is tried first when configured.

## Important limits

- A configured provider is not proof that its key, account, model entitlement, billing or network access works. Make a real test request after deployment.
- Usage metadata is returned when the provider supplies it. Costs are not fabricated; reliable cost reporting requires a maintained price table per model.
- This release provides optional independent second-model critique, but not consensus voting or automatic answer rewriting. It does not perform web research, tool execution, publishing, WhatsApp sending or payments. Those require separate audited workflows and owner approval gates.
- Provider SDK/API behaviour changes. Keep model IDs configurable and test provider adapters before changing production defaults.
