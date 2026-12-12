# HANDOFF — EXEC-2026-12-11

**Repository:** `aresmaeily/shekar-saham` · **Branch:** `exec/six-agent-2026-12-11` (local; NOT pushed — no write access)
**Base:** `7a41563968dc5ac5d57f5f3d7ac3a674e735ee58` (origin/main, unchanged since 2026-11-14)
**Code commit:** `3808ef8208554d3732b0e2f504e064ee4419e42b` · **Execution-records commit:** the commit that adds this file (its SHA is recorded in the delivered bundle manifest, not inside itself).
`EXECUTION_STATE.json.head_sha` = the last code commit.

## Completed this stage (evidence in TASK_REGISTRY.md)
- Baseline audit of GitHub + exact-SHA CI at 7a41563 (4/4 success; Vercel failure non-gating).
- Battery reproduced at baseline: 3231 passed / 1 skipped / 0 failed.
- New real-browser sweep found and fixed D-01 (CSP-refused inline handlers), D-02 (forex 404 polling), D-03 (mobile/tablet overflow), D-04 (E2E silently skipped behind a proxy); SEC-01 orjson removed (unfixed advisories).
- Six-agent registry, lifecycle guard + git hooks (pre-commit, pre-push, termination guard) — executed: pre-commit PASS on 3808ef8; refusal probes: staged `data/shekar.db` → REFUSED; push to `refs/heads/main` → REFUSED. Executing the hook found a guard defect (crash on binary blob) — fixed and pinned by test.
- ROADMAP.md currency addendum (Issue #1 owner comment item 4).

## Not done / failing
- No failing tests on the branch (see bundle manifest for the final local run).
- Exact-SHA CI for the branch: not run (no push).
- Phase-by-phase requirement re-derivation P1…AI-7 (T-P1..AI7): NOT_STARTED.

## Agent states
A1 idle (stage closed, waiting for owner push decision) · A2 baseline audit done · A3/A4 no tasks executed this stage · A5 fixes committed · A6 independent re-run requested/recorded in the bundle report.

## Hooks
Enable: `git config core.hooksPath .githooks`. Termination guard: `python scripts/exec_state_render.py && python scripts/exec_guard.py handoff`.

## Apply without push access (owner)
```
git clone https://github.com/aresmaeily/shekar-saham.git && cd shekar-saham
git checkout -b exec/six-agent-2026-12-11 7a41563968dc5ac5d57f5f3d7ac3a674e735ee58
git am /path/to/EXEC-2026-12-11.patch        # or: git fetch /path/to/EXEC-2026-12-11.bundle exec/six-agent-2026-12-11
git push -u origin exec/six-agent-2026-12-11  # then open a DRAFT PR; do not merge before 4/4 checks on the exact head SHA
```

## Next three concrete actions
1. Push the branch (owner or after access is granted), open a draft PR, record test-backend / build-docker / windows-validation / build-installer by run+job id on the exact head SHA.
2. Download/refresh the installer artifact (7a41563 artifact expires 2026-12-14 09:42 Tehran) and run the owner-device guide (R-1/R-2).
3. Start T-P1..AI7 with P1: re-derive every 02_EXECUTION_ROADMAP P1 requirement against HEAD with a test reference per row.
