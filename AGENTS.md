# AGENTS.md — how any agent runtime must work in this repository

Read first: `docs/execution/HANDOFF.md` → `docs/execution/EXECUTION_STATE.json` → `docs/execution/AGENT_REGISTRY.md`.

- Six logical agents (A1 orchestrator, A2 auditor, A3 data, A4 quant/AI, A5 engineer, A6 QA/security); contracts in AGENT_REGISTRY.md.
- Enable the lifecycle hooks once per clone: `git config core.hooksPath .githooks` (guard: `scripts/exec_guard.py`).
- Before stopping: `python scripts/exec_state_render.py && python scripts/exec_guard.py handoff` must PASS.
- Never: push to `main` or `release/web-rc1` (PR #2), force-push, rewrite history, flip `AI2_ENABLED`/`SCHEDULER_ENABLED`/`verified`, add `'unsafe-inline'` to the CSP, activate a live source/LLM provider/notification/broker path, commit credentials or `data/` stores.
- Evidence rule: a claim needs a SHA + path + command + result. Green CI is per exact SHA. Owner-gated items stay OWNER_GATED.
- Tests: `cd backend && python -m pytest tests -q`; real browser: start `uvicorn app.main:app` (DATA_SOURCE=mock) then `RADAR_E2E_BASE_URL=http://127.0.0.1:8000 python -m pytest e2e -q` and `python scripts/browser_sweep.py`.
