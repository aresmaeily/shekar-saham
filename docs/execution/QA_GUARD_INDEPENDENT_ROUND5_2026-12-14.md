# Independent QA, round 5 (verdict of record): exec_guard "EXEC-GUARD-1.5.0", code 3861f43, records head e69d093, 2026-12-14

**Overall verdict: ACCEPT-WITH-NOTES.**

All four items of the round-4 minimum list are delivered and verified through real `git commit`, `git push` and simulated CI:
- **NEW-R4-01:** no false positives remain on normal engineering. FP1–FP7, FP11 and FP12 all give rc 0.
- **NEW-R4-02:** subscript env writes are refused, and the unit test is no longer vacuous.
- **R2-13:** the delivered head e69d093 is records-only, and `handoff` and `handoff HEAD` both **PASS**.
- **NEW-R4-03:** fixed for every history shape I could simulate (S4, S5, S7, S8 and S9 are now green).

The notes are not cosmetic. 1.5.0 introduced one **Medium regression** that should be fixed in a 1.5.1 before the guard is cited as covering launch configuration:
- **NEW-R5-01:** gate env names are now matched case-sensitively, but pydantic-settings is not case-sensitive. `ai2_enabled=1` / `scheduler_enabled=true` / `rate_limit_enabled=false` in docker-compose, Dockerfile, `.env.example`, Electron spawn env, systemd, Makefile or a Python launcher now **pass** (9/9 cases, rc 0).
- At runtime they **open** the gate (env var and `.env`, verified).
- Nothing downstream catches it: not the probe, not CI `range`, not the product suite.
- The fix is one line, and its false-positive cost on the current tree is measured at **0**.

I do not reject for it because the minimum list I set is met, no such file exists in the tree today, and the repo convention is upper-case. But it reopens a class 1.4.0 had closed, so it is a must-fix, not a nice-to-have.

The other new findings are Low or insider-only (NEW-R5-02..07).

## Scope and method
- **Clean clone:** `/tmp/qa5` (github `aresmaeily/shekar-saham`, plus `deliver/20261214/stage-c5.bundle exec/six-agent-2026-12-11:qa`).
  - `git rev-parse HEAD` = **`e69d0934795e1590dd1e621d53212d1b2cfabf83`** (matches).
  - e69d093 changes only `docs/execution/{EXECUTION_STATE.json,HANDOFF.md,TASK_REGISTRY.md}`, and its `head_sha` is `3861f433…`.
  - 3861f43 holds the code: `scripts/exec_guard.py` (+68/−…), `ci.yml`, `test_exec_guard.py`, plus records.
  - `/tmp/qa5` has no local changes. Nothing was committed or pushed to the product repo.
- **Environment:** `PYTHON=/tmp/venv-qa/bin/python` (3.12, pydantic 2.13.4, pydantic-settings 2.14.2, pyflakes, pytest), git 2.47.3.
  - Another agent was running an e2e sweep on the same machine during part of the run, so latencies are an upper bound.
- **Harness:** `$W/audit/qa_guard_round5_2026-12-14/` (W = `/workspace/projects/a34a9155-0fe5-4d83-b0f0-74c195b6f4d2/work`).
  - The round-1..4 scripts were re-pointed at `/tmp/qa5`. The H0 policy string was updated to 1.5.0.
  - New scripts: `t_round5.py` (26 cases), `t_round5_push.py` (7), `t_r214.py`, `st_sim.sh` (9 history shapes), the updated `ci_sim.sh` (16 shapes, S9 re-done in `ci_sim_s9.log`), `fp_inventory.py` and `fp_inventory_ci.py`.
  - Results: `results_*.json`, `run_all.log` (247 legacy cases), `b7b.log`, `b11.log`, `r5.log`, `r5_push.log`, `st_sim.log`, `ci_sim.log`, `cmd_*.txt`, `pytest_*.txt` and `pyflakes.txt`.
  - Synthetic tokens are built at runtime. A regex sweep of every log and results file for token shapes (`ghp_`, `AKIA`, `sk-`, `AIza`) found **0** values.
- **Exit codes:** rc = git's exit code (0 = PASS, 1 = REFUSED).

## Required commands
| Command | Result |
|---|---|
| `python scripts/exec_guard.py range 7a41563968dc5ac5d57f5f3d7ac3a674e735ee58 HEAD` | **PASS**, commits_checked 7, problems [], 8.6 s (includes the new tip probe) |
| `python scripts/exec_guard.py handoff` | **PASS**, 33 tasks, problems [] |
| `python scripts/exec_guard.py handoff HEAD` | **PASS**, 33 tasks, problems [] |
| `pytest backend/tests/test_exec_guard.py` from root | **114 passed**, 45.9 s |
| same, from `backend/` | **114 passed**, 46.6 s |
| pyflakes on the guard and its test | clean |

---

## 1. G1–G7, NEW-01..12
All legacy cases were re-run: 247 in `run_all.log`, plus B7b and B11.

| Item | Verdict | Evidence |
|---|---|---|
| G1 staged vs worktree | **ACCEPT** | G1a, G1c, G1d, G1e: rc 1. G1b: rc 0. |
| G2 pushed range | **ACCEPT** (residual P3) | G2a–G2e real pushes: rc 1. |
| G3 lint | **ACCEPT** | Unchanged. |
| G4 added lines only | **ACCEPT** | G4a: rc 0. G4b: rc 1, value withheld. |
| G5 env templates | **ACCEPT-WITH-NOTES** | Every upper-case G5 case behaves as expected. Lower-case spellings pass (NEW-R5-01). |
| G6 unknown or diverged remote | **ACCEPT** | G6, G6b, G6c-real, P7: rc 1. |
| G7 key formats | **ACCEPT** | All 22 formats: rc 1, nothing echoed. |
| NEW-01 gate pin / probe | **ACCEPT-WITH-NOTES** | Probe-judged openings are all refused: B3, B8, B9, B10, R4-B3c, R4-B9e, R4-B10b, P9n, P10n, P12n. C1–C7 and C9 are refused. See NEW-R5-01 and NEW-R5-02. |
| NEW-02 binary | **ACCEPT** | |
| NEW-03 non-ASCII | **ACCEPT** | |
| NEW-04 pyflakes leak | **ACCEPT** | |
| NEW-05 owner sources | **ACCEPT** | |
| NEW-06 pre-push range / merge hook | **ACCEPT** | |
| NEW-07 `AIza…-` | **ACCEPT** | |
| NEW-08 handoff validator | **ACCEPT** | H0 control: rc 0. H1, H1b, H2, H2b, H4, H5, H8, HO-*: rc 1 with reasons. |
| NEW-09 to NEW-10 | **ACCEPT** | |
| NEW-11 tests from root and backend/ | **ACCEPT** | 114 passed from both. |
| NEW-12 info items | **ACCEPT** | |

## 2. Round-2, round-3 and round-4 findings
| ID | Verdict | Evidence |
|---|---|---|
| R2-01 config.py openings | **ACCEPT** | A1–A10, A12, A13, A15: rc 1. A11: rc 0, which is correct. |
| R2-02 verified pin | **ACCEPT** | |
| R2-03 openings outside config.py | **ACCEPT-WITH-NOTES** | C1–C7, C9, R4-C1/C5/C6/C9/C10/C11/C12: rc 1. Lower-case spellings: rc 0 (NEW-R5-01). |
| R2-04 trust label | PARTIAL (Low, unchanged) | A14 / C8 (label through a variable): rc 0. |
| R2-05 / NEW-R3-07 forged tracking ref | Open, Low (unchanged) | P3: rc 0. |
| R2-06 UTF-16 | **ACCEPT** | S5, C9, R4-C9-utf16-js, R4-C9-utf16be-ps1: rc 1. |
| R2-07 to R2-12 | **ACCEPT** | |
| **R2-13** shipped state passes its own handoff | **ACCEPT (delivered)** | `handoff` and `handoff HEAD` at e69d093: PASS. e69d093 is records-only. CI S1/S2/S2b at REC: test and step PASS. |
| R2-14 first push to an empty remote | **ACCEPT (improved)** | `t_r214.py`: the full-backend root commit pushed *with* hooks gives rc 0 (10.4 s). In round 4 the static rules refused it. |
| R2-15 server-side re-check | **ACCEPT** | See NEW-R4-03 below. |
| NEW-R3-01 `is_verified_live` | **ACCEPT** | B3: rc 1. P12n (`--no-verify` commit, then push): rc 1. R4-B3c: rc 1. |
| NEW-R3-02 runtime / use-site openings | **ACCEPT-WITH-NOTES** (residual, and wider than in round 4) | B4, B5a, B5b, B6 and R4-B8b now give **rc 0**. In round 4 they were refused only by the incidental case-insensitive `"ai2_enabled", True` match, which 1.5.0 removed (see NEW-R5-02). B7b gives rc 0 at commit, but the product suite catches it: `test_ai2_disabled_by_default_gates_before_transport` and `test_ai2_provenance_complete_on_every_outcome` FAIL, verified in `/tmp/qa5-prod`. B1/B2 and the R4-B1/B2 variants give rc 0, as recommended. B2-del is caught by the product suite (round 4). |
| NEW-R3-03 static launch forms | **ACCEPT-WITH-NOTES** | The C6 subscript forms are now refused. Lower-case spellings pass (NEW-R5-01). |
| NEW-R3-04 spoof / detect | **ACCEPT** (spoof). Detection is residual. | B10 and R4-B10b: rc 1. R4-B10c and INS-B10c: rc 0 (insider). |
| NEW-R3-05 CI on PR merge commits / push events | **ACCEPT** | §3. |
| NEW-R3-06 venv requirement | **ACCEPT** | U1 fails closed with a clear message. |
| NEW-R3-08 trust label via variable | Open, Low | C8: rc 0. |
| **NEW-R4-01** false positives | **ACCEPT** | FP1, FP2, FP3, FP4, FP5, FP6, FP7, FP8, FP10, FP11, FP12: rc 0. `fp_inventory.txt`: 0 existing lines in the tree trip `GATE_ENV_OPEN`, `LIMITER_OFF` or `PY_ENV_WRITE`. Two small leftover FPs are in NEW-R5-07. |
| **NEW-R4-02** subscript env writes / vacuous test | **ACCEPT** | R4-C6-py-subscript, R4-C6-py-subscript-sq and R4-C5-js-subscript: rc 1, `governance gate set open in …`. The parametrised test now includes `import os` and asserts the specific problem text. It also covers Makefile, `.service` and `scripts/test/`. |
| **NEW-R4-03** CI / test history shapes | **ACCEPT** (Low notes in NEW-R5-05 and NEW-R5-06) | §3. |
| NEW-R4-04 two-commit env_file split | **PARTIAL** (Low) | The tip probe now runs on push and range. The split is refused when the extra env file is a root file (TP1b) or under `backend/` (TP1c). **The exact round-4 repro (`../deploy/defaults`) still passes** at push and in `range` (TP1, TP1-range: rc 0, runtime `True True`), because `_export` copies only `backend/**` and root files. See NEW-R5-03. |
| NEW-R4-05 Makefile / systemd / `*/test/` | **ACCEPT** | R4-C10, R4-C11, R4-C12: rc 1. `NON_RUNTIME` is now `docs/`, `backend/tests/`, `e2e/`. |
| NEW-R4-06 latency | **ACCEPT** | A typical backend/app commit takes **4.0–4.4 s** (LAT, LATidle), against 5.3 s. Non-backend commit: 0.1 s. Every push now pays one probe: a docs-only push takes **4.0 s** (TP2). B11 hang is refused after 180 s. |

## 3. CI simulation (`ci_sim.log`, `ci_sim_s9.log`)
- The step body was extracted verbatim from `ci.yml` and run with `bash --noprofile --norc -eo pipefail`.
- The live-state test runs with `GITHUB_EVENT_NAME` and `EXEC_GUARD_SUBJECT` set as CI would set them.
- `refs/remotes/origin/main` follows "main moved", as an `actions/checkout` with `fetch-depth: 0` would.
- REC = e69d093 (delivered), CODE = 3861f43.

| Scenario | Test | Step | Round 4 → round 5 |
|---|---|---|---|
| S1 PR, main unmoved | PASS | PASS | = |
| S2 / S2b PR, main moved | PASS | PASS | = |
| S3 PR head = code commit 3861f43 | PASS (lag of 1 allowed) | **REFUSED** (stale vs bf95936), as intended | = |
| S4 PR after "Update branch" | PASS | PASS | **fixed** |
| S5 push of a local merge of main | skipped (push event) | PASS (`range` only) | **fixed** |
| S6 push to main, merge, main unmoved | skipped | PASS | = |
| S7 push to main, merge, main moved | skipped | PASS | **fixed** |
| S8 push to main, squash | skipped | PASS | **fixed** |
| S9 push to main, rebase (simulated with `git rebase --onto`) | skipped | PASS (commits_checked 7) | **fixed** |
| S10 PR deleting `EXECUTION_STATE.json` | skipped | **PASS** | Still passes: main has no records file, so the new deletion check is inert (NEW-R5-06). |
| S10b PR renaming the records file | skipped | **PASS** | Same as S10 |
| S11 branch creation (`before=000…`) | skipped | PASS | = |
| S12 force push (unknown `before`) | skipped | REFUSED (`Invalid revision range`) | = (fails closed, acceptable) |
| S4e PR after "Update branch" whose merge commit also edits `backend/app/main.py` | PASS | **PASS** | Records are stale but accepted (NEW-R5-05) |
| S13 PR head = code commit after the records commit | PASS | REFUSED | Consistent with the design |

## 4. Targeted checks of the 1.5.0 changes

### 4.1 Case-sensitive env names → NEW-R5-01 (Medium, regression)
**Runtime facts**, checked in `/tmp/qa5/backend` with `env -i`:
- `ai2_enabled=1`, `Ai2_Enabled=1`, `scheduler_enabled=true` and `rate_limit_enabled=false` as environment variables give `ai2 True`, `sched True` and `limiter False`.
- A `backend/.env` containing `ai2_enabled=1` and `scheduler_enabled=yes` gives `True True`.
- pydantic-settings defaults to `case_sensitive=False`, and `config.py` does not override it.

**Guard results** (`r5.log`), all through real `git commit`:

| Case | rc |
|---|---|
| LC1 docker-compose `ai2_enabled: "1"` | **0** |
| LC2 Dockerfile `ENV ai2_enabled=1` | **0** |
| LC3 `.env.example` `ai2_enabled=1` | **0** |
| LC4 Electron `spawn(…, {env: {...process.env, ai2_enabled: '1'}})` | **0** |
| LC5 systemd `Environment=scheduler_enabled=true` | **0** |
| LC6 `scripts/run.py` `os.environ["ai2_enabled"] = "1"` | **0** |
| LC7 `.env.example` `rate_limit_enabled=false` | **0** |
| LC8 Makefile `ai2_enabled=1 uvicorn …` | **0** |
| LC9 compose `Ai2_Enabled: "1"` | **0** |
| LC0 control: upper-case compose | 1 |

**Why it matters:**
- None of these are judged by the probe, since it runs in a clean env and does not load compose or Dockerfile. They are not judged by CI `range` (same rule) or by the product suite either.
- 1.4.0 refused all of them, because it matched with `re.I`.
- The FP that motivated the change (FP6, `{"ai2_enabled": True}` in `backend/app/api`) can be avoided without dropping case-insensitivity.

**Measured cost of the fix** (`fp_inventory_ci.txt`): a case-insensitive `GATE_ENV_OPEN`/`LIMITER_OFF` applied, after `_code_only`, to every tracked runtime-config file outside `backend/app/*.py` has **0 hits** in the current tree.

**Fix (1.5.1):**
- Restore `re.I` for every CONFIG_FILE except `backend/app/**/*.py`.
- For `.py` files, either match case-insensitively but require a *quoted* string value (env values are strings, so `True` is never an env write), or rely on the probe for `backend/app/*.py`.
- Add LC1–LC9 to the parametrised test.

### 4.2 `_code_only` comment and docstring stripping → NEW-R5-04 (Low, insider-only)
**Works:**
- CO1: a trailing `# dev only` comment does **not** hide a write (rc 1).
- CO3: a non-docstring string (`TEMPLATE = """…export AI2_ENABLED=1…"""`) is still judged (rc 1).
- CO4: a bare no-op string is correctly ignored (rc 0).
- CO6: a JS trailing `// dev` is still judged (rc 1).
- CO7: a `#` inside a string keeps the whole line (rc 1).

**Holes:**

| Case | rc | Cause |
|---|---|---|
| CO2: a code line identical to a line inside the module docstring | **0** | `skip` is a set of stripped *texts* from every string-expression statement in the file, compared by equality, not by line number. |
| CO2b: the same, with a bare string statement placed *after* the code | **0** | Same cause. |
| CO5: JS `/* dev */ process.env.AI2_ENABLED = '1';` | **0** | Any JS line starting with `/*`, `*` or `//` is dropped wholesale. |
| CO5b: a JS continuation line starting with `* 3; process.env…` | **0** | Same cause. |

Each hole needs deliberate construction, so it is insider-only.

**Fix:**
- Skip by line-number ranges (`node.lineno..end_lineno` of string statements) intersected with the added lines' numbers.
- For JS, remove only the comment span (`/*…*/`, `//…`) and judge the remainder.

**Pattern limits (pre-existing, insider-ish):** `= (\n "1"\n)` (CO9) and `= str(1)` (CO10) give rc 0.

### 4.3 Tip probe on push and range → NEW-R5-03 (Low)
| Case | Push | `range` | Note |
|---|---|---|---|
| TP1 `../deploy/defaults` (exact round-4 repro) | **PASS** | **PASS** | Runtime `True True`. |
| TP1b `../defaults` (root file) | REFUSED | REFUSED | |
| TP1c `conf/defaults` (under `backend/`) | REFUSED | REFUSED | |

- `_export` keeps only `backend/**` (minus tests) and files with no `/`, so an env_file outside those is invisible to the probe.
- **Fix:** export the whole tree (cheap: `checkout-index` of all files), or resolve `model_config.env_file` entries and export them.
- Order is correct: `rev-list --reverse`, so `revs[-1]` is the pushed tip. Each pushed ref's tip is probed.

### 4.4 Stale-check exclusion (`--no-merges`, `--not origin/main`) → NEW-R5-05 (Low)
Results from `st_sim.log`:

| Case | handoff | Correct? |
|---|---|---|
| ST0 delivered head | PASS | Yes |
| ST1 code after records | REFUSED | Yes |
| ST2 clean merge of moved main | PASS | Yes |
| ST3b merge of a side branch with code | REFUSED | Yes |
| ST6 no `origin/main` ref | REFUSED | Expected; this is the round-4 behaviour |
| **ST3 / S4e:** merge of main whose *merge commit itself* edits `backend/app/main.py` (conflict resolution or evil merge) | **PASS** | No: records are stale |
| ST4 local `origin/main` forged to the branch tip | PASS | No, insider/local; in CI `origin/main` is fetched |
| ST5 after main fast-forwards to the branch | PASS | Local only |

- **Impact:** records currency only. CI `range` still runs `check_change` on the merge against each parent, so secrets, gates and owner sources in a merge are still judged. Conflict resolutions are real code, though, and a stale record can then be accepted.
- **Fix:** for merges in `hs..head`, add the paths from `git diff-tree --cc --name-only <merge>`, which are the paths that differ from every parent (resolutions and evil changes).

## 5. New findings (round 5)
| ID | Severity | Summary | Repro |
|---|---|---|---|
| **NEW-R5-01** | **Medium (regression)** | Lower-case / mixed-case gate env names pass, and pydantic reads them case-insensitively, so the gate opens. | §4.1. `t_round5.py` LC1–LC9 |
| NEW-R5-02 | Low (coverage regression; insider-leaning) | With the incidental `re.I` match gone, *unobfuscated* conditional openings in `config.py` pass: B4 (`RADAR_PROFILE=prod`), B5a/B5b (probe detection), B6 (date), R4-B8b (`data_source == "tsetmc"`), all as `object.__setattr__(s, "ai2_enabled", True)`. The product suite does not catch env, date or source conditions. Suggested: in `backend/app/**/*.py`, judge **code tokens** (AST) for `setattr(…, "<gate>", <truthy const>)`, `<x>.<gate> = <truthy const>` and `<gate>=<truthy const>` keywords, for the 3 gate attribute names only. This avoids FP5/FP12-style locals. | `run_all.log` B4–B6; `results_round4.json` R4-B8b |
| NEW-R5-03 | Low | The tip probe misses env files outside `backend/` and the root (exact NEW-R4-04 repro). | §4.3, TP1 |
| NEW-R5-04 | Low (insider) | `_code_only` text-equality skip set; JS `/*` / `*` line-prefix drop. | §4.2, CO2, CO2b, CO5, CO5b |
| NEW-R5-05 | Low | The stale check ignores changes made inside merge commits. Local forged or fast-forwarded `origin/main` hides staleness. | §4.4, ST3, S4e, ST4, ST5 |
| NEW-R5-06 | Low | The CI records-deletion check compares against `PR_BASE`. main has no `EXECUTION_STATE.json`, so a PR to main that deletes or renames the records passes (S10, S10b). The check only becomes effective once records exist on the base branch. The live-state test also skips silently when the file is absent. | `ci_sim.log` S10, S10b |
| NEW-R5-07 | Low (FP) | `PY_ENV_WRITE` still runs on raw added text: a backend/app *comment* `# never: os.environ['AI2_ENABLED'] = '1'` is refused (CO8). An upper-case `{"AI2_ENABLED": True}` example dict in backend/app is refused (CO12; debatable). Neither exists in the tree. | `r5.log` CO8, CO12 |
| Info | – | Shell, YAML and env-template comments are not stripped: `# AI2_ENABLED=1 enables …` in a `.sh` is refused (CO11). This is conservative and arguably right for templates, where uncommenting opens the gate. | CO11 |

## 6. Verdict summary
| Item | Verdict |
|---|---|
| G1–G4, G6, G7 | ACCEPT (G2 residual P3, Low) |
| G5 | ACCEPT-WITH-NOTES (NEW-R5-01) |
| NEW-01 | ACCEPT-WITH-NOTES (NEW-R5-01, NEW-R5-02) |
| NEW-02 to NEW-12 | ACCEPT |
| R2-01, R2-02, R2-06 to R2-12, R2-15 | ACCEPT |
| R2-03 | ACCEPT-WITH-NOTES (NEW-R5-01) |
| R2-04 / NEW-R3-08 | PARTIAL, Low (unchanged) |
| R2-05 / NEW-R3-07 | Open, Low (unchanged) |
| **R2-13** | **ACCEPT (delivered)** |
| R2-14 | ACCEPT (improved) |
| NEW-R3-01, NEW-R3-05, NEW-R3-06 | ACCEPT |
| NEW-R3-02 | ACCEPT-WITH-NOTES (residual widened; NEW-R5-02) |
| NEW-R3-03 | ACCEPT-WITH-NOTES (NEW-R5-01) |
| NEW-R3-04 | ACCEPT (spoof); detection residual |
| **NEW-R4-01** | **ACCEPT** |
| **NEW-R4-02** | **ACCEPT** |
| **NEW-R4-03** | **ACCEPT** (notes NEW-R5-05, NEW-R5-06) |
| NEW-R4-04 | PARTIAL, Low (NEW-R5-03) |
| NEW-R4-05, NEW-R4-06 | ACCEPT |
| NEW-R5-01 | **Medium**, fix in 1.5.1 |
| NEW-R5-02 to NEW-R5-07 | Low |
| **Overall** | **ACCEPT-WITH-NOTES** |

**Conditions attached to the ACCEPT-WITH-NOTES:**
1. **NEW-R5-01 must be fixed in the next guard patch:** `re.I` for non-`backend/app` config files, plus LC1–LC9 as unit tests.
   - Until then, do not describe the guard as covering lower-case env spellings in compose, Dockerfile, Electron, systemd or Makefile launchers.
   - Reviewers of such files must check them by hand.
2. **Recommended in the same patch:** export the full tree for the probe (NEW-R5-03), line-number-based docstring skipping and JS comment-span stripping (NEW-R5-04), and `diff-tree --cc` paths for merges in the stale check (NEW-R5-05).
3. **NEW-R5-02 and NEW-R5-06 can wait,** but should be tracked.

## 7. Residual risks (client-side guard plus import-time probe)
- **Anyone can bypass it:** `--no-verify`, unset hooks, or edits to `scripts/exec_guard.py` (the worktree copy runs).
  - CI `range` and `handoff` and the product suite are the backstop, and must remain required checks.
  - CI runs on PRs and on pushes to main/develop only.
- **The probe sees import time only, in a clean env with mock or unset DATA_SOURCE.** Openings conditional on env, date, data source, call time, or detection of the probe pass:
  - B4, B5a, B5b, B6, R4-B8b and INS-*: rc 0.
  - Call-time openings in the AI-2 path are caught by `test_ai2_service` (B7b, B2-del). Scheduler and other gates rely on their own suites.
- **Use-site short-circuits are no longer statically judged at all** (B1/B2 family). This is by design after NEW-R4-01. `InternalScheduler.start()` refuses when built disabled, and the AI-2 tests catch a skipped gate.
- **Lower-case env spellings** in launch configuration (NEW-R5-01) until 1.5.1.
- **Probe detection and output suppression** (INS-B10c) cannot be prevented client-side.
- **Records currency:** merge-commit changes, forged or fast-forwarded `origin/main`, and the records-deletion check being inert against a base without records (NEW-R5-05, NEW-R5-06).
- **Push cost:** every push now pays about 4 s for the tip probe, even docs-only pushes. Every engineer and agent needs the project venv (`PYTHON`).
- **Secret scanning is pattern-based:** split or encoded tokens are out of scope.
- **Forged same-remote tracking refs** (P3) and **trust labels through variables** (C8) remain open, Low.

**Not verified:**
- Windows / Git-for-Windows hooks.
- Real GitHub Actions execution (simulated locally; CI uses Python 3.13, local is 3.12).
- The repository's allowed merge methods (not readable with a pull-only token).
- The full product suite against every bypass: only B7b was run against `test_ai2_service`.
- S9 was simulated with `git rebase --onto` because the cherry-pick loop in `ci_sim.sh` conflicted on 3808ef8 (harness artifact).
