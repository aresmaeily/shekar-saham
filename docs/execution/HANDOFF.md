# HANDOFF — EXEC-2026-12-17

**Repository (canonical, owner confirmation OD-1 pending):** `aresmaeily/shekar-saham` (id 1319630577). `Hhh1370/radar-bourse` is unrelated — never a patch target. RADAR CHART features are out of scope.
**Branch:** `exec/six-agent-2026-12-11` — pushed; **Draft PR #3** (base `main`), **NOT merged, not ready for review**. PR #2 (`release/web-rc1`, head 84576ce) untouched.
**Base:** `7a41563968dc5ac5d57f5f3d7ac3a674e735ee58`. **Code head recorded here:** `81736ceb129b4b190a511a2562f9846daff1dce2` (EXEC-GUARD 1.5.7). The records commit that carries this file follows it.
**Commits after the last pushed head `279e53d94ce004d59248797688edfad48b776e0e`:** `f09e505` (EXEC-GUARD 1.5.4) → `0c7f203` (T-P1-F02 provider error classes) → `1817b17` (1.5.5) → `e6aca42` (1.5.6) → `cc0bcc3` (1.5.6 self-scan fix) → `81736ce` (1.5.7) → records.
**Policy:** `EXEC-GUARD-1.5.7 (2026-12-17, round-11 NEW-R11-03 CLI quote/empty-value regression; independent-QA round-10: restore 1.5.4 line/CLI rules beside the AST check NEW-R10-02, uvicorn env-file variable NEW-R10-03, config.py shapes NEW-R10-01, dotenv alias/stream + JS concat NEW-R10-04, compose flow/-f NEW-R10-05, symlinks NEW-R10-06)`.

## Evidence levels (kept separate)
| Level | What exists |
|---|---|
| Local testing (81736ce) | battery 3501 passed / 1 skipped / 1 expected records-lag failure; guard tests 238 passed + 1 expected records-lag failure; `exec_guard.py range 7a41563..81736ce` PASS 23 commits; whole-tree false-positive scan 8 pre-existing / 0 new; pip-audit no known vulnerabilities; pyflakes: 7 pre-existing findings in untouched test files, none in changed files |
| P1 real browser (1817b17; app code identical to 0c7f203 and 81736ce) | e2e 20/20 in each mode: DATA_SOURCE=mock; tsetmc unreachable (→ mock_fallback, synthetic, is_live false, error_code `tsetmc: timeout`); auto default (`tsetmc: timeout; brsapi: no API key configured`); recovery (restart into mock, error_code empty). Sweep 32 tabs / 96 checks, 0 console/page/HTTP/overflow failures. **SYNTHETIC/MOCK only.** |
| GitHub Actions (exact SHA) | **279e53d (previous PR head):** CI run 49892358622 (test-backend job 153756439422; build-docker job 153758040928), Windows validation run 49892358711 / job 153756439461, installer run 49892365911 / job 153756480880 → artifact **17042872482** (sha256:0d6a2036e9a3541cd7a234889b364b43a3d25c4c2ad08dc28e9d1eda978862ab, 114,431,437 B, UNSIGNED, expires 2027-01-15 20:07 UTC). History: 9210f62 CI 49855119480 / artifact 17026119806 (sha256:b560ae09…918f). **No CI yet for f09e505…81736ce or this records head** — recorded after push in the next records commit / owner report. |
| Independent QA | r9 → 1.5.4 ACCEPT-WITH-NOTES; r10 → 1.5.5 REJECT; r11 → 1.5.6 REJECT (one regression); r11b → 1.5.7 ACCEPT-WITH-NOTES. Reports QA_GUARD_INDEPENDENT_ROUND9/10/11/11B_2026-12-17.md. Round 11b also found NEW-R11B-01 (Medium-High: quoted / variable / split shell spellings of the env-file flag in start.sh) and NEW-R11B-02 (Medium: a .py command string ending in the flag) — present in 1.5.4–1.5.7, open; NEW-R11B-03 Low false positive (README table row). |
| Owner-device operational testing | **none** — OWNER_DEVICE_INSTALLER_TEST.md prepared |
| Owner approval | **none recorded** — OWNER_DECISIONS.md |

## Guard residual risk (tracked, not fixed; guard NOT claimed fully secure)
- **NEW-R7-01 (Medium):** with no ruleset on main, a PR can edit ci.yml / the guard itself and the CI step passes — the CI guard is advisory until the owner ruleset (OD-3) is active and verified.
- **Env-file class is KNOWN-OPEN** (IND-QA r11): NEW-R11-01 (uvicorn env-file variable built in pieces), R11-02 (flag assembled in code), R11-04 (env file set in a helper module that config.py imports), R11-05 (shell sources the fixture or copies it to .env at runtime), R11-06 (YAML key spellings), R11-07 (guard self-exemption from the CLI rule), R11-08 (false positives; also NEW-R11B-03 README table row, and the 1.5.6 compose `-f` rule is not docs-exempt — QA reports quote it with the flag in backticks). IND-QA recommends CODEOWNERS for start.sh, electron/, Dockerfile, compose files, backend/app/core/.
- Older: NEW-R7-04 remainder, NEW-R7-06..09, NEW-R5-05/06, client `--no-verify` bypass. Convention NEW-R8-04: docs never carry a bare gate-opening line.

## P1
`e2e/test_p1_vertical_slice.py` + `backend/tests/test_p1_provider_error_classification.py`. P1-F01 fixed (symbol trust chip). **T-P1-F02 TESTED at 0c7f203:** bounded, secret-free error classes; fail-closed; mock fallback never LIVE/VERIFIED. Open: the `connect` class is unit-tested only (sandbox returns timeout/proxy). **No live-data acceptance claimed.**

## Next actions in dependency order
1. Exact-SHA CI on the pushed records head + installer workflow_dispatch (workflow 408228501); record run/job/artifact IDs.
2. Owner: OD-3 ruleset (closes NEW-R7-01), OD-4/OD-5 device test + signing, OD-6 Vercel, OD-13 connector; others as needed.
3. P2 re-derived against current HEAD (ROADMAP_REQUIREMENTS_T0C06.md is 2acb0e2-based, not current-HEAD acceptance) → P3 → G2 (independent) → P4/P5/P6 → AI-1 → AI-2 (gated) → AI-MA → AI-3 … AI-7.

## Gates (unchanged)
AI2_ENABLED 0 · SCHEDULER_ENABLED 0 · verified False · live_data disabled · broker disabled · llm_provider disabled · trust SYNTHETIC_OR_PAPER. `declared_complete=false`.

## Enable hooks / verify
`git config core.hooksPath .githooks`; `export PYTHON=<venv>/bin/python`. `python scripts/exec_state_render.py && python scripts/exec_guard.py handoff`.
