# GitHub push package — LEGACY OpenAI-first upgrade

This ZIP is a **patch package**, not a replacement repository. Extract it and copy the included files into the root of the existing `intelligence-core-upgrade` branch, preserving the folder paths. Review the diff before committing.

## Included paths

1. `.env.example`
2. `.gitignore`
3. `.github/workflows/nexus-check.yml`
4. `app/intelligence/core.py`
5. `app/intelligence/README.md`
6. `app/nexus/router.py`
7. `tests/test_intelligence_core.py`
8. `RELEASE_NOTES_OPENAI_FIRST.md`

## Suggested commit message

`Upgrade LEGACY to reliable OpenAI-first intelligence core`

## Before committing

- Confirm you are on `intelligence-core-upgrade`, not `main`.
- Confirm the seven replacement paths above match the ZIP paths.
- Do not upload `.env`, `test_env.env`, databases, `data/`, Python caches, or the Vosk model directory.
- Do not change Render production settings or merge this branch yet.

## After pushing

Wait for the GitHub Actions run. A green run validates syntax, the curated tests, app imports and schema creation; it does not validate a live OpenAI API call. Then review the branch diff and test in staging before requesting production approval.
