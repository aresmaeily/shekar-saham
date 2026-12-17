# AGENTS.md — how any agent runtime must work in this repository

Read first: `docs/execution/HANDOFF.md` → `docs/execution/EXECUTION_STATE.json` → `docs/execution/ROADMAP_REQUIREMENTS_T0C06.md`.

- Responsibility model (owner directive 2026-12-14): ONE accountable lead programmer implements, documents and tests; the 17 governance roles are review checklists, not runtimes; independent QA is a separate read-only reviewer and is never self-certified. Do not spawn autonomous coding-agent teams. The product's governed Multi-Agent capability (AI-MA) is unaffected.
- Enable the lifecycle hooks once per clone: `git config core.hooksPath .githooks` (guard: `scripts/exec_guard.py`; hooks: pre-commit, pre-merge-commit, commit-msg, pre-push).
- **Set `PYTHON` to the project venv** (e.g. `export PYTHON=$PWD/.venv/bin/python` after `pip install -r backend/requirements.txt pyflakes`). Any change under `backend/app/` runs a behavioural gate probe that imports the backend; without the project's dependencies the hook REFUSES (gates are never assumed closed).
- Before stopping: `python scripts/exec_state_render.py && python scripts/exec_guard.py handoff` must PASS.
- Never: push to `main` or `release/web-rc1` (PR #2), force-push, rewrite history, flip `AI2_ENABLED`/`SCHEDULER_ENABLED`/`verified`, add `'unsafe-inline'` to the CSP, activate a live source/LLM provider/notification/broker path, commit credentials or `data/` stores.
- Evidence rule: a claim needs a SHA + path + command + result. Green CI is per exact SHA. Owner-gated items stay OWNER_GATED.
- Tests: `cd backend && python -m pytest tests -q`; real browser: start `uvicorn app.main:app` (DATA_SOURCE=mock) then `RADAR_E2E_BASE_URL=http://127.0.0.1:8000 python -m pytest e2e -q` and `python scripts/browser_sweep.py`.
