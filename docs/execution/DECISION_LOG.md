# DECISION LOG — EXEC-2026-12-11 (additive; earlier decisions are never rewritten)

| Date | Decision | Reason / evidence | By |
|---|---|---|---|
| 2026-12-11 | Scope this stage to shekar-saham only; radar-chart deferred | owner chat instruction 2026-12-11 21:49 Tehran | owner |
| 2026-12-11 | Lifecycle hooks implemented as git hooks + `scripts/exec_guard.py`, not runtime-specific config | runtime is not Claude Code/Codex; directive §5.3 says use real supported mechanisms | A1 |
| 2026-12-11 | Fix D-01 in markup (delegated listeners), never by adding `'unsafe-inline'` to CSP | security assertion must not be weakened (§12) | A5, accepted A6 |
| 2026-12-11 | SEC-01: drop orjson instead of pinning another version | pip-audit: no fixed orjson release; only 3 `dumps` call sites; JSON export never claimed byte identity | A5, accepted A6 |
| 2026-12-11 | SW cache bumped v3-0-20 → v3-0-21 with recorded counter-pin notes in 8 tests | established repo discipline; changed precached assets | A5 |
| 2026-12-11 | windows.yml step label "7/7 expected" left unchanged though the suite now has 9 tests | label only; no count assertion in the step; avoid workflow churn without CI access | A1 |
| 2026-12-11 | No push, no PR, no CI claims for this branch | write permission absent; deliver patch + bundle per directive §13 | A1 |
