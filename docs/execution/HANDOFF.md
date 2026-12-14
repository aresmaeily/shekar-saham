# HANDOFF — EXEC-2026-12-14

**Repository (canonical):** `aresmaeily/shekar-saham` (id 1319630577). `Hhh1370/radar-bourse` is a different repository with unrelated history — never a patch target (BASELINE_AUDIT.md §2026-12-14).
**Branch:** `exec/six-agent-2026-12-11` — local only, **NOT pushed, NOT merged** (connector `aresmaeily2` is pull-only).
**Base:** `7a41563968dc5ac5d57f5f3d7ac3a674e735ee58` (origin/main, unchanged since 2026-11-14).
**Commits on base:** `3808ef8` (D-01..D-04, SEC-01) → `920dbc0` (2026-12-11 records, guard 1.1.0) → `5d74439` (guard 1.2.0, D-05) → `2acb0e2` (guard 1.3.0) → `bf95936` (guard 1.4.0 + records) → `3861f433b6b4f526fd7e291bd6bc597d3d1b33ce` (guard 1.5.0) → `e69d093` (records) → `233a810104bdd3c380f383e14c044ae21a3cb543` (guard 1.5.1) → records-only head (SHA in the delivery manifest). `EXECUTION_STATE.head_sha` = last code commit.

## Done this stage (evidence: TASK_REGISTRY.md, local evidence bundle EXEC-2026-12-14)
- Repository identity reconciled (T-0C-01).
- Delivery package EXEC-2026-12-11 audited: checksums OK, ancestry OK, patch tree = bundle tree, 46 files, no protected paths, no credentials.
- Clean-checkout reproduction at 920dbc0 **did not fully reproduce** the delivered claims: e2e 8/9 (22 x HTTP 429) and the sweep default gave 64 checks, not 96. Root cause fixed (D-05); at 5d74439 clean: battery 3306/1/0, e2e 10/10 limiter ON 0 x 429, sweep 96/96 clean.
- Lifecycle guard: independent QA rejected 1.1.0 (round 1), 1.2.0 (round 2) and 1.3.0 (round 3); round 4 rejected 1.4.0; **round 5 (verdict of record) ACCEPTED 1.5.0 WITH NOTES**; its Medium condition NEW-R5-01 is fixed in 1.5.1 (TESTED locally, independent re-check pending).
- T-0C-06: 51 roadmap requirements re-derived and their mapped tests executed — 46 TESTED, 5 OWNER-GATED (ROADMAP_REQUIREMENTS_T0C06.md). TESTED is the ceiling.
- CI workflow gains a server-side guard step (effective only once pushed; NOT-VERIFIED).

## Not done / blocked
- Exact-SHA CI (test-backend, build-docker, windows-validation, build-installer) and a new installer artifact: BLOCKED on push access (the 7a41563 artifact expired 2026-12-14 09:42 Tehran).
- Windows installation acceptance: OWNER-GATED (owner device).
- P1 → … → AI-7 deep verification: NOT_STARTED beyond the contract-level mapping (directive §8 order is preserved; nothing later is declared complete).

## Enable hooks / verify
`git config core.hooksPath .githooks` and `export PYTHON=<project venv>/bin/python`. Termination guard: `python scripts/exec_state_render.py && python scripts/exec_guard.py handoff`.

## Owner: apply without granting access
```
git clone https://github.com/aresmaeily/shekar-saham.git && cd shekar-saham
git fetch /path/to/EXEC-2026-12-14.bundle exec/six-agent-2026-12-11:exec/six-agent-2026-12-11
git push -u origin exec/six-agent-2026-12-11     # then open a DRAFT PR; do not merge before 4/4 checks on the exact head SHA
```

## Next actions in dependency order
1. Owner: write access (or push the bundle) → draft PR → record the 4 required checks + guard step by run/job id on the exact head SHA; download the new installer artifact.
2. Owner: device test R-1/R-2 with that artifact; branch ruleset; Vercel decision.
3. P1 deep verification: launch → symbol → trusted (synthetic-labelled) data → deterministic measurement journey in a real browser, with source identity / freshness / provenance / data-quality assertions; then P2, P3, G2 (independent), P4–P6, AI-1 … AI-7.
