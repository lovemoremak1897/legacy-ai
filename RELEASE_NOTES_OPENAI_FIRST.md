# LEGACY OpenAI-first reliability upgrade

Baseline source snapshot: `33f81509c90e53d320c414a944cecd8524ad430b`

## Files in this coordinated patch

- `.env.example` — OpenAI-only settings and bounded reliability controls.
- `.gitignore` — excludes credentials, local databases, runtime data, caches and local speech models.
- `.github/workflows/nexus-check.yml` — deterministic CI test discovery, app import and database schema checks.
- `app/intelligence/core.py` — OpenAI Responses API gateway, bounded retries, circuit breaker, prompt/memory/token bounds, safe errors and optional distinct-model review support.
- `app/intelligence/README.md` — operating behavior, limitations and release checks.
- `app/nexus/router.py` — optional second-model review is explicitly reported and failure of that optional review does not discard a successful primary answer; review telemetry is recorded.
- `tests/test_intelligence_core.py` — OpenAI-first and reliability behavior tests.

## Validation performed on this source snapshot

- `python -m compileall -q app` — passed.
- `python -m pytest --import-mode=importlib -q tests app/nexus/tests` — 24 passed.
- Application import — passed using a temporary SQLite test database.
- Required NEXUS schema creation — passed using a temporary SQLite test database.
- No live OpenAI API request was made. CI also does not prove the configured Render API key/model can complete a live request.

## Deployment notes

Keep the existing Render `DATABASE_URL`, `NEXUS_API_KEY` and `NEXUS_OWNER_API_KEY` unchanged. Confirm `OPENAI_API_KEY` exists in Render without copying it into GitHub. Keep `OPENAI_MODEL=gpt-6.2-sol`. Leave `OPENAI_REVIEW_MODEL` blank until a distinct model ID has been verified for the API account. Do not run a database reset or upload local database files.

Deploy to a staging service first if available. Run health/status, one controlled completion, metrics, NEXUS dashboard and approval-gate checks before promoting to production. Do not merge or deploy without owner approval.
