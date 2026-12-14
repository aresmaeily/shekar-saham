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
| 2026-12-14 | Canonical repo = `aresmaeily/shekar-saham`; `Hhh1370/radar-bourse` is unrelated (no shared history; 7a41563 absent) and is never a patch target; owner confirmation recorded as OWNER-GATED | GitHub API 2026-12-14; directive 2026-12-14 §3 | LEAD |
| 2026-12-14 | Responsibility model: one accountable lead programmer; the 17 governance roles are checklists; independent QA is a separate read-only reviewer context, never self-certified. A1..A6 labels retired (mapped LEAD / IND-QA) | directive 2026-12-14 §2 | owner directive |
| 2026-12-14 | Independent QA round 1 REJECTED EXEC-GUARD-1.1.0 (T-0C-05 → REJECTED); round 2 REJECTED 1.2.0 | QA_GUARD_INDEPENDENT_2026-12-14.md, …_ROUND2_… | IND-QA |
| 2026-12-14 | Gate enforcement moved from line-shape pins to a behavioural probe (import the changed tree in a clean subprocess and read the resolved Settings / trust context); a probe that cannot import refuses (gates are never assumed closed) | R2-01..03 showed static pins are bypassable | LEAD |
| 2026-12-14 | CI re-runs the guard (`handoff`, `range <PR base> <head>`) because hooks are client-side and skippable | R2-15 | LEAD |
| 2026-12-14 | D-05: e2e pacing models every real limiter bucket; the limiter stays enabled; e2e sweep covers tablet (768) too; browser_sweep fails on HTTP failures/overflow | clean rerun at 920dbc0: e2e 8/9 with 22 x 429 | LEAD |
| 2026-12-14 | Prior claim "sweep 96/96" at the default settings corrected: the 2026-12-11 default was 2 viewports (64); 96 required `--viewports desktop,tablet,mobile`. Default is now 3 viewports | clean rerun 2026-12-14 | LEAD |
| 2026-12-14 | RADAR CHART features (requirements-matrix §B: chart types, drawing tools, layouts, replay, chart indicators) recorded OUT-OF-SCOPE for RADAR BOURSE; not re-derived, not in backlog | directive 2026-12-14 §1 | owner directive |
| 2026-12-14 | T-0C-06 status ceiling is TESTED: contract tests passing at the SHA prove neither runtime nor operational behaviour | directive §11 | LEAD |
| 2026-12-14 | Independent QA round 3 REJECTED EXEC-GUARD-1.3.0 (is_verified_live not probed; pydantic boolean spellings; CI would fail on PR merge commits; records not shipped). 1.4.0 addresses the round-3 minimum list; round 4 runs on the final head | QA_GUARD_INDEPENDENT_ROUND3_2026-12-14.md | IND-QA / LEAD |
| 2026-12-14 | Accepted residual: a client-side guard plus an import-time probe catches accidental/careless gate opening and leaks; it cannot prove a gate closed against a deliberate insider (runtime conditions, probe detection, editing the guard). Server-side CI re-check + branch protection (owner item #5) + the product's own gate tests are the remaining layers | round-3 report §risks | LEAD |
| 2026-12-14 | Records convention: a code commit may carry records that lag by exactly that commit; the next records-only commit names it in head_sha. The live-state test enforces that bound (no open-ended skip); CI judges the PR head, never the synthetic merge commit | NEW-R3-05 | LEAD |
