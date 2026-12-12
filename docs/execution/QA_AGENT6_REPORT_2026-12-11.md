# Agent 6 QA / security audit — 3808ef8 (+ uncommitted exec_guard work), 2026-12-11

Verdict: code fixes ACCEPT; ship-readiness REJECT until D1 (e2e rate-limit) is fixed; exec_guard REJECT (gate checks bypassable, false positives).

| # | Check | Command | Result | Verdict |
|---|---|---|---|---|
| 1 | Backend tests @3808ef8 (clean worktree) | `pytest tests -q -p no:cacheprovider` | 3243 passed, 1 skipped, 0 failed (37.1 s) | ACCEPT |
| 2a | E2E, exact brief command (rate limiter default ON) | `RADAR_E2E_BASE_URL=…:8011 pytest e2e -q` | 8 passed, 1 FAILED: test_tab_sweep[390-844] — 429s on 9 tabs | REJECT |
| 2b | E2E, test_tab_sweep.py alone, fresh server | same, single file | 2 passed | info |
| 2c | E2E, RATE_LIMIT_ENABLED=0 | full e2e | 9 passed | info |
| 2d | browser_sweep desktop,tablet,mobile | scripts/browser_sweep.py | 32 tabs / 96 checks, 0 console, 0 page, 0 HTTP, 0 overflow | ACCEPT |
| 3a | JSON exports (backtest/optimize/walkforward, normal + never-enter strategy) | TestClient POST format=json | all 6: 200, application/json, strict-valid JSON, payloads contain only builtin types, no NaN/Inf | ACCEPT |
| 3b | Gates / CSP / XSS | diff grep + read | no change to AI2_ENABLED, SCHEDULER_ENABLED, verified, CSP header, main.py; no new innerHTML/eval sink; ↗ link uses encodeURIComponent; no inline on*= left in frontend | ACCEPT |
| 3c | ↗ delegation | Playwright click | navigates to /symbol?s=…; capture-phase stop also blocks every listener on the anchor + bubble listeners (behaviour wider than old inline handler; no current consumer broken; row handlers already ignore button,a) | ACCEPT (note) |
| 3d | Forex realtime guard | 23 s on #/forex | 0 /full requests, 0 console errors | ACCEPT |
| 3e | CSS media rule | computed style @1440 | desktop tables stay display:table; rule only ≤768px | ACCEPT |
| 3f | windows-installer.yml + counter-pins | diff | orjson removed from bundle list + import smoke only; pins v3-0-20→v3-0-21 1:1; electron test adds `orjson not in workflow` | ACCEPT |
| 4 | pip-audit | `pip-audit -r backend/requirements.txt` (2.10.1) | No known vulnerabilities; control: orjson==3.11.9 → PYSEC-2026-4403/4405/4406 | ACCEPT |
| 5 | exec_guard tests | `cd backend && pytest tests/test_exec_guard.py` | 7 passed (7 errors if run from repo root: conftest can't import app) | ACCEPT |
| 5b | exec_guard adversarial | scratch clone | see G1–G6 | REJECT |

## Defects
D1 e2e/test_tab_sweep.py:23-45 + .github/workflows/windows.yml:165-197 — suite trips RateLimitMiddleware general limit (150 req/min/IP, backend/app/core/rate_limiter.py); CI W6 runs full e2e with limiter ON after W1–W5 → windows-validation likely red after push. Also the W6 step name still says "7/7 expected".
G1 scripts/exec_guard.py:85-94,107 — pre-commit check_gates reads working tree, not index. Repro: open AI2 in config.py, git add, restore WT from HEAD → PASS.
G2 scripts/exec_guard.py:132 — pre-push checks working tree, not pushed commit. Repro: commit opening AI2, restore WT, push line for that sha → PASS.
G3 scripts/exec_guard.py:108-112 + .githooks/* — hook default python3 has no pyflakes → every .py commit REFUSED; files with pre-existing pyflakes findings (6 in backend/tests, e.g. test_golden_set.py:30) refused on any edit.
G4 scripts/exec_guard.py:100-106 — scans whole blob, not added lines: any edit of backend/tests/test_memory_audit_sqlite.py (:137 fake sk- key) REFUSED.
G5 scripts/exec_guard.py:33 — .env.sample/.env.template refused (only .env.example allowed).
G6 scripts/exec_guard.py:128-131 — unknown remote sha (not fetched) reported as "non-fast-forward" (fail-closed, wrong message).
G7 scripts/exec_guard.py:41-50 — misses ENCRYPTED/PGP private keys and Google AIza keys.
Minor: backend/tests/test_exec_guard.py test 6 depends on live docs/execution/EXECUTION_STATE.json.
Observation: main repo data/market_cache.json + data/shekar.db were rewritten during the audit by another process (not by the /tmp/qa-wt runs; no absolute paths in tests).
