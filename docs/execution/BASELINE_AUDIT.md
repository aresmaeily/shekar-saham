# BASELINE AUDIT — EXEC-2026-12-11 (Agent 2, reviewed by Agent 1)

Read 2026-12-11 (Asia/Tehran evening) from the GitHub API and a fresh clone. Scope per owner instruction of 2026-12-11: **shekar-saham only** (radar-chart deferred by the owner).

## Repository state
| Item | Value |
|---|---|
| main | `7a41563968dc5ac5d57f5f3d7ac3a674e735ee58` (== directive's audited baseline; no newer commits) |
| release/web-rc1 (PR #2 head) | `84576ce4103202e4395218fd629be6fcf85a5aad` — 7 commits ahead of main, 0 behind; PR #2 open, unmerged, **not touched** |
| other branch | `v0/repository-access-verification-b6f5622a` = `9b30cbd222a06a5d63f13d70b00f0948a926018c` |
| Release | `v3.0.0` (target `91ba473…`), asset `RADAR-BOURSE-Setup-3.0.0-unsigned.exe` 114,610,589 B |
| Issue #1 | open; owner comment 2026-11-08 |
| Access used | connector login `aresmaeily2`: pull=true, push=false on this repo |

## Exact-SHA CI at main 7a41563 (read 2026-12-11)
| Check | Run | Job | Conclusion |
|---|---|---|---|
| test-backend | 43565027117 | 132356860603 | success |
| build-docker | 43565027117 | 132357188351 | success |
| windows-validation | 43565027096 | 132356860572 | success |
| build-installer | 43565027016 | 132356860334 | success |
| Vercel (status, non-gating) | dpl_4gWDoAbp6LqvoxKaQHpvb9h4Nn2w | — | failure |

Installer artifact at this SHA: id `14102072416`, `windows-installer-unsigned-7a41563…`, 114,512,999 B, archive digest `sha256:6d8148679e8ec393c41ddf41e634b6bcf056c4b38e6d7d11840879f4caa5dc10`, **expires 2026-12-14 09:42 Tehran** — UNSIGNED.

## Local reproduction at 7a41563 (Linux, Python 3.12.16, this environment)
- Backend battery: **3231 passed / 1 skipped / 0 failed** (80.9 s) — matches the recorded count.
- Browser E2E: first run **7 skipped** (root cause D-04: probe routed through an ambient proxy); with loopback-only probe **7/7 passed**.
- Real-browser sweep (new `scripts/browser_sweep.py`, 32 tabs × desktop 1440 + mobile 390): **defects not seen by earlier records** —
  - D-01 CSP `script-src 'self'` refuses inline handlers: console errors on final/hunt/portfolio/settings; the ↗ link's stopPropagation and the «بروزرسانی عالی» button were dead.
  - D-02 forex chart polls `/api/symbol/XAUUSD/full` (TSE-only) → HTTP 404 every 10 s, interval never cleared.
  - D-03 horizontal page overflow at 390 px: chartpro 131, forex 71, loops 169, strategylab/backtestcenter/forwardcenter/aistudio/dataquality 582 px.
- pip-audit: **orjson 3.11.9 — PYSEC-2026-4403, -4405, -4406**; no fixed release (3.13.0 still flagged). CI's fail-closed audit step would refuse the next push.
- Gates confirmed closed in code: `AI2_ENABLED` default "0" (config.py:118), `SCHEDULER_ENABLED` default "0" (config.py:171).

## Issue #1 owner-comment items (2026-11-08) re-checked at 7a41563
| Item | State at baseline |
|---|---|
| AI3 plan PENDING/BLOCKED contradiction | closed earlier (dated currency header present, history preserved) |
| STATUS/INDEX tied to HEAD | closed earlier |
| Install guide + manifest stale (b1d1c3c) | updated earlier to 2e6d0fb artifact — **now stale again**: that artifact expired 2026-12-08; current is 14102072416 (above) |
| ROADMAP.md too general | **still open** → closed additively this stage |
| Matrix reconciliation | addendum present earlier |
| Vercel root cause | recorded non-gating (architecture mismatch); still failing |
| Branch ruleset | still owner item |

## Environment limits (not product defects)
No Docker daemon, no Windows host, no Android SDK in this environment; no push permission.

## 2026-12-14 — repository identity and delivery-package audit (directive 2026-12-14 §3–§4)
- `aresmaeily/shekar-saham`: repo id 1319630577, owner aresmaeily, not a fork, default branch main = `7a41563968dc5ac5d57f5f3d7ac3a674e735ee58` (unchanged since 2026-11-14). Product identity: `RADAR_BOURSE_MASTER_HANDOFF.md` §1 ("historical/technical repository slug shekar-saham").
- `Hhh1370/radar-bourse`: repo id 1414669740, created 2026-10-11, static PWA dashboard updated by a bot; `commit_get 7a41563…` → HTTP 422 "No commit found"; compare → 404. **Unrelated history — never a target for this patch.**
- Connector permissions on both: pull only (push=false, admin=false).
- Delivery zip sha256 `8cb4d0b510599a0c2d9392b2497aeeb86f3bba0d38ad1e5f0b52126ca8633ae4`; inner SHA256SUMS: patch/bundle/evidence OK.
- Bundle verifies (sha1), single head `920dbc0`, requires `7a41563`. Commit order: `3808ef8` (parent 7a41563) → `920dbc0` (parent 3808ef8). `git am` of the patch on 7a41563 yields tree `7cee57c2…` = bundle head tree.
- Changed files 7a41563..920dbc0: 46 (list in evidence `changed_files.txt`); no `data/`, `.db`, `.env`, owner-source or release-branch paths; no credential patterns in added lines (only runtime-built test strings/regex literals); CSP `'unsafe-inline'` appears only in assertions/docs forbidding it; gate defaults AI2_ENABLED "0", SCHEDULER_ENABLED "0" unchanged.
- **Reproduction at 920dbc0 from a clean clone:** battery 3255/1/0 ✔; pyflakes ✔; pip-audit clean ✔; **e2e 8 passed / 1 FAILED** (22 x HTTP 429) ✘ — the delivered "9/9" did not reproduce → D-05; sweep default produced **64** checks (2 viewports), not 96 → claim corrected; guard 1.1.0 → REJECTED by independent QA.
- Inconsistency found in the delivered records: EXECUTION_STATE.head_sha = 3808ef8 while the delivered head was 920dbc0 and the guard's own handoff passed it (guard defect R2-08 class, fixed in 1.3.0).
