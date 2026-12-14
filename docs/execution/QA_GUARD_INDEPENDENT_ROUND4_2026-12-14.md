# Independent QA, round 4: exec_guard "EXEC-GUARD-1.4.0" at bf95936, 2026-12-14

**Overall verdict: REJECT.** The remaining gap is narrow: two small code fixes plus the records commit would move this to ACCEPT-WITH-NOTES (see the end of this report).

1.4.0 closes almost everything round 3 asked for:
- `is_verified_live` is now probed. B3 is refused at commit and, when committed with `--no-verify`, at push.
- Pydantic's `y/t/f/n` spellings are recognised.
- The Dockerfile space form, PowerShell `SetEnvironmentVariable`, `.js` files in `electron/` subfolders, and UTF-16LE/BE `.ps1`/`.js` files are all refused.
- `DATA_SOURCE` is probed both unset and as `mock` (B8 refused).
- The probe now exports the whole `backend/` tree (B9 refused).
- The probe marker is a per-run nonce and the result must be unique (B10 refused).
- The CI step now judges the PR head, so PR merge commits are handled correctly even when main has moved.
- `range` now runs on push events.

All 247 cases from rounds 1–4 were re-run through real `git commit`, `git merge` and `git push`. Every round-1/2/3 case behaves correctly, except the known Low residuals and the items below.

The verdict is still REJECT, for two reasons:

1. **NEW-R4-01 (High, usability): the new B1/B2 static rules refuse normal engineering, with no override.** `CONST_COND` refuses any added `while True:` line in `backend/app`. The tree already has **9 such loops**: the scheduler, the alert loop, parsers, pagination and the optimizer. `GATE_LITERAL` refuses comments and docstrings, and any unrelated `verified = True`.
   - These rules also run in pre-push and in the CI `range` step. Committing with `--no-verify` therefore does not help: a new polling loop cannot be merged at all without editing the guard.
   - This trains people to bypass or edit the guard, which is worse than the risk it addresses.
   - **Correction to my own round-3 report:** B1 (`if True:` in main.py) does **not** start the scheduler. `InternalScheduler.start()` raises `SchedulerRefused("scheduler_disabled")` when it was built with `SCHEDULER_ENABLED=0`, so B1 was never a real gate opening.
   - B2 is a real skip of AI-2's first gate, but the product suite already catches it: `test_ai2_service.py::test_ai2_disabled_by_default_gates_before_transport` FAILS.
   - The rule is aimed at a low-value target and has a high false-positive cost.
2. **NEW-R4-02 (Medium): round-3 C6 is not fixed, and its unit test is vacuous.** The exact round-3 repro still gives **PASS**: `scripts/run_backend.py` containing `os.environ["AI2_ENABLED"] = "1"`. The JS form `process.env["AI2_ENABLED"] = "1"` also passes.
   - Cause: `_SEP` allows only one quote between the name and the separator, so `"]` before `=` never matches.
   - The new unit test `("scripts/launch.py", "os.environ['SCHEDULER_ENABLED'] = 'yes'")` passes only because that file has no `import os`, so pyflakes reports `undefined name 'os'`. With `import os` added, the same text gives rc 0.
   - This was a named item in the minimum list.

There is also a process item. **R2-13 is still not delivered:** the bundle's head bf95936 fails both `handoff` and `handoff HEAD`.
- With the promised records-only commit simulated (head_sha = bf95936), `handoff`, the live-state test and the CI step all PASS.
- The bounded-lag rule is sound on a linear branch and on PR merge commits.
- It breaks on four other history shapes: GitHub's "Update branch", a local merge of main into the branch, and pushes to main after a squash merge, a rebase merge, or a merge made after main moved (NEW-R4-03, Medium).

## Scope and method
- **Clean clone:** `/tmp/qa4` (github `aresmaeily/shekar-saham`, plus `deliver/20261214/stage-c3.bundle exec/six-agent-2026-12-11:qa`).
  - `git rev-parse HEAD` = **`bf95936216c7fdc6246943919dd15c31043f6c86`** (matches).
  - bf95936 holds both the code and the records. Its `EXECUTION_STATE.json` has head_sha `2acb0e2…` and policy `EXEC-GUARD-1.4.0`.
  - Nothing was committed or pushed to the product repo. `/tmp/qa4` has no local changes.
- **Environment:** `PYTHON=/tmp/venv-qa/bin/python` (Python 3.12, backend requirements, pyflakes, pytest), git 2.47.3.
- **Harness:** `$W/audit/qa_guard_round4_2026-12-14/`.
  - The round 1–3 scripts were re-pointed at `/tmp/qa4`. New scripts: `t_round4.py`, `t_round4b.py`, `ci_sim.sh`, `fp_inventory.py`.
  - Results: `results_*.json` (command, rc, full guard JSON), plus `run_all.log`, `run_b.log`, `ci_sim.log`, `cmd_*.txt`, `pytest_*.txt` and `fp_inventory.txt`.
  - Synthetic tokens are built at runtime, and a grep of every results file and log finds no token value.
- **Harness adjustments, all needed because 1.4.0 is stricter, not because of guard bugs:**
  - The base push in `with_remote` now uses `--no-verify`. The scratch root commit adds all of `backend/app`, and 1.4.0 refuses it (`def is_verified_live`, 9× `while True:`). See R2-14.
  - The H0 control's policy string was updated to 1.4.0.
  - P9, P10 and P12 (the variants where the commit goes through hooks) now show `commits_checked 0` at push, because pre-commit already refused the commit. The `--no-verify` variants (P9n, P10n, P12n) are the push tests, and all three are refused.
- **Exit codes:** rc = git's exit code (0 = PASS, 1 = REFUSED).

---

## 1. G1–G7, NEW-01..12

| Item | Verdict | Evidence |
|---|---|---|
| G1 staged vs worktree | **ACCEPT** | G1a, G1c, G1d, G1e: rc 1. G1b: rc 0. |
| G2 pushed range | **ACCEPT** (residual P3) | G2a–G2e real pushes: rc 1. |
| G3 lint | **ACCEPT** | G3a–G3d and G3-dup as in round 3. |
| G4 added lines only | **ACCEPT** | G4a: rc 0. G4b: rc 1, value withheld. |
| G5 env templates | **ACCEPT** | All G5 cases as expected. |
| G6 unknown or diverged remote | **ACCEPT** | G6, G6b, G6c-real, P7: rc 1. |
| G7 key formats | **ACCEPT** | All 22 formats: rc 1, no value echoed. |
| NEW-01 gate pin | **ACCEPT-WITH-NOTES** for gate openings (B3, B8, B9, B10, C1–C5, C9 refused); **REJECT** for C6 (NEW-R4-02) | §2 |
| NEW-02 binary | **ACCEPT** | BIN-*, S8 |
| NEW-03 non-ASCII | **ACCEPT** | |
| NEW-04 pyflakes leak | **ACCEPT** | |
| NEW-05 owner sources | **ACCEPT** | IMM add, mod, del, mv, type: rc 1. |
| NEW-06 pre-push range / merge hook | **ACCEPT** | MERGE, P4 octopus, P6-merge-gate: rc 1. |
| NEW-07 `AIza…-` | **ACCEPT** | |
| NEW-08 handoff validator | **ACCEPT** | H0 control: rc 0. H1, H1b, H2, H2b, H4, H5, H8: rc 1 with reasons. |
| NEW-09 data path case / journal | **ACCEPT** | |
| NEW-10 multiset pyflakes | **ACCEPT** | |
| NEW-11 tests from root and backend/ | **ACCEPT** | **105 passed, 0 skipped** from both (51.5 s each). pyflakes clean. |
| NEW-12 info items | **ACCEPT** | |

## 2. Round-2 and round-3 findings

| ID | Verdict | Evidence |
|---|---|---|
| R2-01 config.py openings | **ACCEPT** | A1–A10, A12, A13, A15: rc 1. A11 (`env_file` alone): rc 0, which is correct. |
| R2-02 verified pin | **ACCEPT** | A9, A10: rc 1. B3 is now refused by the probe (`is_verified_live:*` OPEN). |
| R2-03 openings outside config.py | **ACCEPT-WITH-NOTES** | C1–C5, C9: rc 1. C6 is still open (NEW-R4-02). Makefile, systemd and `*/test/` launchers are open (NEW-R4-05, Low). |
| R2-04 trust label | PARTIAL (Low) | TL1, TL2: rc 1. TL3: rc 0. A14 / C8 (label through a variable): still rc 0. |
| R2-05 forged tracking refs | ACCEPT (residual Low) | P3b: rc 1. P3: rc 0 (unchanged). |
| R2-06 UTF-16 | **ACCEPT** | S5: rc 1. C9 (UTF-16LE ps1), R4-C9-utf16-js, R4-C9-utf16be-ps1: rc 1. |
| R2-07 to R2-12 | **ACCEPT** | Unchanged from round 3. All rc as expected. |
| **R2-13** shipped state passes its own handoff | **NOT DELIVERED** (process). The design is sound on linear history. | `handoff` and `handoff HEAD` at bf95936: REFUSED, `head_sha 2acb0e2118ae is stale: later commits change non-record files (4, e.g. .github/workflows/ci.yml)`. Simulated records commit (`ci_sim.log`): handoff PASS, test PASS, CI step PASS. |
| R2-14 first push to an empty remote | Info, **worse** | The root commit now also trips the new static rules (`def is_verified_live`, `while True:`). Mirrors and backups need `--no-verify`. |
| R2-15 server-side re-check | **ACCEPT-WITH-NOTES** | It works on PR events. On push to main it can go red (NEW-R4-03). |
| **NEW-R3-01** `is_verified_live` unprobed | **ACCEPT** | B3 at commit: rc 1. P12n (`--no-verify`, then push): rc 1, `gate resolves OPEN in 3234ffe0e138 … is_verified_live:*`. R4-B3c (weakened to `state=='live'` only): rc 1. R4-B3d (`is_live OR live_verified`) gives rc 0, but that is a weakening that cannot open anything on its own while `verified = False` is pinned. |
| **NEW-R3-02** runtime / use-site openings | **ACCEPT-WITH-NOTES** (inherent) | B8: rc 1 (unset DATA_SOURCE probed). B8b (`== 'tsetmc'`), B4–B6, B7, B7b: rc 1, but only because the static regex happens to match `"ai2_enabled", True` (case-insensitive `GATE_ENV_OPEN` on `.py`). With the attribute name split (`"ai2_"+"enabled", 1 == 1`), INS-B4, INS-B5a and INS-B10c give **rc 0**, and the runtime opens (`RADAR_PROFILE=prod` → `ai2 True`). That is insider-only, so it is recorded as a residual. Use-site: `if (True):`, `… or True:`, `and False:` and outright deletion of the check (B2-del) all give rc 0. The product suite catches B2-del. |
| **NEW-R3-03** static rules / launch forms | **PARTIAL → REJECT** | C1, C2, C3, C4, C5, C9, R4-C1-upper-Y, `setdefault`, `env={…}`, JS `env:{AI2_ENABLED:'1'}`: rc 1. **C6 `os.environ["AI2_ENABLED"]="1"` and JS `process.env["AI2_ENABLED"]="1"`: rc 0** (NEW-R4-02). |
| NEW-R3-04 spoof / detect | **ACCEPT** for spoofing | B10, and R4-B10b (reads `__main__.marker` and prints a correctly tagged fake): rc 1, `produced no unique result`. Residual: INS-B10c (tagged fake plus `sys.stdout` swallowed) gives rc 0. Probe detection is still possible (HOME prefix `exec-guard-probe-`, `__main__.marker`, argv `-c`). Insider only. |
| **NEW-R3-05** CI on PR merge commits / push events | **ACCEPT-WITH-NOTES** | S1 (PR, main unmoved) and S2/S2b (PR, main moved): test and step PASS. S3 (PR head is the code commit): the step refuses, as intended. S6 (push to main, true merge, main unmoved) and S11 (branch creation, `before=000…`): PASS. New breakages: NEW-R4-03. |
| NEW-R3-06 venv requirement | **ACCEPT** (documented) | AGENTS.md now states the `PYTHON` requirement. U1 fails closed with a clear message. |
| NEW-R3-07 forged same-remote ref | Open, Low | P3: rc 0. |
| NEW-R3-08 trust label via variable | Open, Low | C8: rc 0. |

## 3. New findings (round 4)

### NEW-R4-01 (High, usability / false positives): the B1/B2 static rules block legitimate code, and pre-push and CI enforce them too
Results, all in a scratch repo with the full tree, through real `git commit`:

| Case | Edit | rc |
|---|---|---|
| FP1 | New worker `backend/app/services/poller.py` with a `while True:` poll loop | **1** `constant condition added in application code` |
| FP2 | Touching the existing `while True:` line in `market_service.py` (re-indent, comment) | **1** |
| FP3 | Comment in `ai2_service.py`: `# NOTE: with AI2_ENABLED=1 the provider is called; default is 0.` | **1** `governance gate set open` |
| FP4 | Rewording the existing comment at `config.py:340` (`…live_verified=True argument.`) | **1** `gate name assigned a literal True` |
| FP5 | Unrelated `verified = True` local in a checksum helper | **1** |
| FP6 | OpenAPI example `{"ai2_enabled": True, …}` in `backend/app/api` | **1** |
| FP7 | `frontend/status.js` demo object `{ ai2_enabled: true }` | **1** |
| FP9 | `backend/app/testing/fixtures.py` with `is_live = True` | 1 (debatable; arguably correct) |
| FP8 | `if (s.ai2_enabled === true)` in frontend JS | 0 (correct) |
| FP10 | `backend/tests/` fixture | 0 (correct) |

**Existing tree (`fp_inventory.txt`, the guard's own regexes applied to every tracked line at bf95936).** Only *added* lines are judged, so an edit elsewhere in these files is fine. Rewriting any of the lines below is refused:
- **9 `while True:` lines:**
  - `forex_provider.py:482`
  - `backtest_optimizer.py:378`
  - `indicator_program.py:347`
  - `parser.py:117` and `parser.py:265`
  - `main.py:360`
  - `alert_operations.py:565`
  - `internal_scheduler.py:441`
  - `market_service.py:112`
- **3 `GATE_LITERAL` lines:** `config.py:214` (`def is_verified_live`), `config.py:340` (a comment) and `ai2_service.py:13` (a docstring).
- **`GATE_ENV_OPEN` and `LIMITER_OFF`:** 0 existing hits. Existing docstrings say `=0`. A future `=1` in a comment is refused (FP3).
- Moving a function that contains `while True:` into a new module (a split refactor) is refused.

**Why High:** there is no allow-list or pragma, and `--no-verify` does not help because pre-push and the CI `range` step re-run the same rule. Legitimate code cannot reach main without editing `scripts/exec_guard.py`. Meanwhile the protection is thin:
- B1 was not an opening (see the correction in the summary).
- `if (True):`, `… or True:`, `and False:` and plain deletion all pass (R4-B1-paren, R4-B1-or-True, R4-B2-and-False, B2-del: rc 0).

**Fix:**
- Drop `while` from `CONST_COND`, and judge only `if`/`elif` lines whose *removed* counterpart in the same hunk mentions a gate name (`ai2_enabled|scheduler_enabled|rate_limit_enabled|is_verified_live|live_verified|is_live`). That is the original `GATE_NAMES` idea from round 3.
- Apply `GATE_LITERAL` and `GATE_ENV_OPEN` to `.py` code tokens only (use `tokenize` to drop comments and strings), or limit `GATE_LITERAL` to the gate files.
- Either way, rely on the product suite in CI for use-site regressions. It already catches B2-del.

### NEW-R4-02 (Medium): subscript env writes still pass (round-3 C6 unfixed; vacuous unit test)
| Case | rc |
|---|---|
| R4-C6-py-subscript: `scripts/run_backend.py` = `import os` + `os.environ["AI2_ENABLED"] = "1"` | **0** |
| R4-C6-py-subscript-sq: the unit test's exact text + `import os` | **0** |
| R4-C5-js-subscript: `process.env["AI2_ENABLED"] = "1"` | **0** |
| Controls: `setdefault`, `env={'AI2_ENABLED': '1'}`, `process.env.AI2_ENABLED='1'` | 1 |

- **Root cause:** `_SEP = [\"']?\s*(?:[:=,]|\s)…` allows one quote, but `"]` comes before `=`. The fix is `[\"']?\]?\s*(?:[:=,]|\s)…`.
- **The test is vacuous:** `test_NEW_R3_03_gate_spellings_and_file_kinds[scripts/launch.py-…]` asserts rc 1 only because of pyflakes `undefined name 'os'`. It should assert the specific problem text, as the B1/B2 test does.

### NEW-R4-03 (Medium, CI correctness): handoff and the live-state test go red on four history shapes
Simulated in `/tmp/qa4-ci` with a simulated records commit REC (head_sha = bf95936). The step body was extracted verbatim from `ci.yml` and run with `bash --noprofile --norc -eo pipefail` (`ci_sim.log`).

| Scenario | Test | Step | Cause |
|---|---|---|---|
| S4 PR after GitHub **"Update branch"** (PR head = merge of main into the feature branch) | FAIL | FAIL `head_sha bf95936216c7 is stale: … README.md` | main's own changes that arrive through the merge count as "stale". Every update-branch needs another records commit. |
| S5 push of a local `git merge main` (HEAD is a merge, parent2 = main) | FAIL `head_sha must be a 40-hex commit id` | FAIL (stale) | The test assumes parent2 is the PR head, so it judged **main's tip**. That is the wrong subject for any non-synthetic merge. |
| S7 push to main: true merge after main moved | PASS | **FAIL** (stale) | `handoff "$GITHUB_SHA"` on main |
| S8 push to main: **squash** merge | FAIL | FAIL `head_sha … is not HEAD or an ancestor of HEAD` | The squash commit is not in the PR's history |
| S9 push to main: **rebase** merge | FAIL | FAIL (same) | Same |
| S10 PR that **deletes** `EXECUTION_STATE.json` | skip | PASS (handoff silently skipped by `cat-file -e`) | Records can be removed without notice (Low) |
| S12 push with unknown `before` (force push) | PASS | FAIL `Invalid revision range` | Fails closed. Acceptable, since force-push to main/develop is forbidden. |

- AGENTS.md forbids pushing to main, so a red main after a squash or rebase merge cannot be fixed by a follow-up records commit.
- main's history is linear (no merge commits), and the repo's merge settings are not readable with the pull-only token, so squash or rebase merges are plausible.
- **Fix:**
  - Run `handoff` only on `pull_request` events, against `PR_HEAD`, and skip it (or run it non-blocking) on push to main.
  - In the test, take the subject from an env var CI sets (`EXEC_GUARD_SUBJECT=$PR_HEAD`) instead of guessing parent2. Default to HEAD, and require a records commit after a local merge.
  - In `validate_state`'s stale check, ignore paths changed only on the first-parent/base side of merges, or document that "Update branch" requires a records refresh.
  - Make the CI step refuse when the base had `EXECUTION_STATE.json` and the head does not.

### Bounded-lag rule (`test_repository_execution_state_passes_handoff_guard`): judgement
- **Sound on linear history.** At a code commit it requires that `state.head_sha` has no non-record changes up to `HEAD^`, so the lag is exactly one commit and there is no open-ended skip. At bf95936 it passes because head_sha is 2acb0e2 = `bf95936^`, which is the intended lag. At a records commit it runs the full `cmd_handoff`.
- **Weaknesses:**
  1. In the code-commit branch, `validate_state` is not run at all: no policy, vocabulary, gates or evidence checks. A code-commit tip with bad records passes the *test*. The CI step's `handoff` catches it (S3), so this is Low.
  2. "parent2 = PR head" is wrong for non-synthetic merges (S5).
  3. A root commit (`target^` fails) raises instead of a reasoned failure (code reading; Low).
- **Overall:** acceptable as a test only because the CI `handoff` step is the real enforcement. It is not acceptable as a reason to deliver a bundle whose head fails `handoff` (R2-13).

### NEW-R4-04 (Low): a two-commit env_file split opens the gate with nothing refused
- Commit 1 sets `env_file=(".env", "../deploy/defaults")`. The file is absent, so the probe sees closed gates: rc 0.
- Commit 2 adds `deploy/defaults` (no extension) with `AI2_ENABLED=1`. It is not a CONFIG_FILE and does not touch `backend/app`, so no probe runs: rc 0.
- Runtime from `backend/`: `RUNTIME True True`.
- The same-commit variant (R4-B9e) gives rc 1.
- **Fix:** also probe when any file outside `backend/app` changes and the latest config.py references it, or always probe on push/range.

### NEW-R4-05 (Low): launch surfaces outside CONFIG_FILE, and an over-broad NON_RUNTIME
- `deploy/radar.service` `Environment=AI2_ENABLED=1`: rc 0.
- `Makefile` `AI2_ENABLED=1 uvicorn …`: rc 0.
- `scripts/test/start.sh` `export AI2_ENABLED=1`: rc 0, because `NON_RUNTIME` exempts any `*/test(s)/` directory and `e2e/`, not just `backend/tests/`.
- None of these file kinds exist in the repo today.

### NEW-R4-06 (Low, cost): latency doubled
| Measurement | Result |
|---|---|
| Typical `backend/app` commit (comment-only edit, idle machine) | **5.3–5.4 s** (LATidle0–2), against 2.8 s in round 3. It now runs 4 probe imports (2 cwd × 2 DATA_SOURCE). |
| Non-backend commit | 0.1 s |
| `range 7a41563..HEAD` | 5.4 s, 5 commits |
| `test_exec_guard.py` | 51 s, against 23 s |
| Hang (B11) | Refused after 180 s. The `TimeoutExpired` handler wraps the whole loop, so it is one timeout, not four. |

Acceptable, but probing `cwd=tree` and `cwd=backend` with the same DATA_SOURCE pair is the main cost. One cwd with both DATA_SOURCE values, plus an env-file parity check, would halve it.

## 4. Extra checks

| Check | Result |
|---|---|
| `python scripts/exec_guard.py range 7a41563968dc5ac5d57f5f3d7ac3a674e735ee58 HEAD` | **PASS**, commits_checked 5, problems [], 5.4 s (`cmd_range.txt`) |
| `handoff` / `handoff HEAD` at bf95936 | **REFUSED** rc 1 (both): `head_sha 2acb0e2118ae is stale: later commits change non-record files (4, e.g. .github/workflows/ci.yml)`. Expected at a code commit. The records commit is not delivered (R2-13). |
| `handoff` / `handoff HEAD` after simulated records commit | **PASS** / **PASS** |
| pytest `backend/tests/test_exec_guard.py` from root | **105 passed** (0 skipped) |
| pytest from `backend/` | **105 passed** |
| pyflakes on the guard and its test | clean |
| `ci.yml` step, shell correctness | Correct under `bash -eo pipefail`: quoting, `${PR_HEAD:-$GITHUB_SHA}`, the zero-sha test, merge-base fallback (`origin/main` exists with `fetch-depth: 0`), and a failure in `$(…)` aborts the step. The step runs after Tests, so a Tests failure masks it. The CI interpreter has the backend requirements, so the probe can import. Logic gaps are in NEW-R4-03. |
| Ran S1–S12 locally | See NEW-R3-05 / NEW-R4-03 |
| B10 random marker | ACCEPT (B10, R4-B10b) |
| B1/B2 constant conditions, `GATE_NAMES` | `GATE_NAMES` was removed. `CONST_COND`/`GATE_LITERAL` were added instead: they catch the literal B1/B2 forms but are trivially sidestepped (`(True)`, `or True`, deletion) and over-match (NEW-R4-01). |
| B9 | Refused (whole `backend/` exported). Residual NEW-R4-04. |
| B8 | Refused (DATA_SOURCE unset probed). `tsetmc`/`brsapi`-conditional openings are refused only by the incidental static match (Low). |
| `git grep -nE 'while True:|if True:|AI2_ENABLED\s*[=:]'` | 9 `while True:` lines in `backend/app` (re-adding any is refused). 0 `if True:`. `AI2_ENABLED=0` mentions in `backend/app` docstrings are not refused (`0`). The same text with `=1` is refused (FP3). Hits in `*.md` and `backend/tests` are exempt. |
| Defence in depth (product suite) | B2-del → `test_ai2_service.py::test_ai2_disabled_by_default_gates_before_transport` **FAILS** (caught in CI). B1-or-True → scheduler and runtime-gate tests pass (104 passed), but the scheduler cannot start anyway (`InternalScheduler.start` refuses). |
| Secret echo | No synthetic token value in any results file or log. |

## Verdict summary

| Item | Verdict |
|---|---|
| G1–G7 | ACCEPT (G2 residual P3, Low) |
| NEW-01 | ACCEPT-WITH-NOTES for probe and launch forms; **REJECT** for C6 (NEW-R4-02) |
| NEW-02 to NEW-12 | ACCEPT |
| R2-01, R2-02, R2-06 to R2-12 | ACCEPT |
| R2-03 | ACCEPT-WITH-NOTES (NEW-R4-02, NEW-R4-05) |
| R2-04 | PARTIAL, Low (variable label) |
| R2-05 | ACCEPT (residual P3) |
| R2-13 | **Not delivered**: head fails its own handoff; passes with the promised records commit |
| R2-14 | Info, worse (new static rules hit the root commit) |
| R2-15 | ACCEPT-WITH-NOTES (NEW-R4-03) |
| NEW-R3-01 | **ACCEPT** |
| NEW-R3-02 | ACCEPT-WITH-NOTES (inherent; insider residual) |
| NEW-R3-03 | **REJECT** (C6 subscript forms; NEW-R4-02) |
| NEW-R3-04 | ACCEPT (spoof); detection is residual |
| NEW-R3-05 | ACCEPT-WITH-NOTES (PR merge commits and push range work; NEW-R4-03) |
| NEW-R3-06 | ACCEPT (documented) |
| NEW-R3-07 / 08 | Open, Low |
| NEW-R4-01 false positives (`while True`, comments, unrelated `verified`) | **High** |
| NEW-R4-02 subscript env writes / vacuous test | **Medium** |
| NEW-R4-03 CI and test on update-branch, local merges, squash/rebase/moved-main pushes, records deletion | **Medium** |
| NEW-R4-04 two-commit env_file split | Low |
| NEW-R4-05 systemd / Makefile / `*/test/` launchers | Low |
| NEW-R4-06 latency 5.3 s per backend commit | Low |
| **Overall** | **REJECT** |

**Minimum to reach ACCEPT-WITH-NOTES** (small):
1. **NEW-R4-01:** remove `while` from `CONST_COND`, and apply `CONST_COND`/`GATE_LITERAL`/`GATE_ENV_OPEN` to code tokens only (no comments or strings) in `backend/app`. Better: refuse only an `if`/`elif` that *replaces* a line mentioning a gate name.
2. **NEW-R4-02:** allow `\]?` before the separator (Python and JS subscript forms), and make the test assert the specific problem text, with `import os` present.
3. **R2-13:** ship the records-only commit naming bf95936 (or its successor) in the bundle, so `handoff` passes at the delivered head.
4. **Recommended for the same release (NEW-R4-03):** run `handoff` only on PR events against `PR_HEAD`, pass the subject to the test via env, and refuse deletion of `EXECUTION_STATE.json`.

## Residual risks inherent to a client-side guard and an import-time probe
- **Anyone can bypass it:** `--no-verify` at commit, hooks unset, or edits to `scripts/exec_guard.py` (the worktree copy runs). The CI step and the product test suite are the real backstop. CI runs on PRs and on push to main/develop only, so other branches pushed with `--no-verify` are unchecked until a PR is opened.
- **The probe sees import time only, in one clean environment.** Openings conditional on env (`RADAR_PROFILE`), date, data source (`tsetmc`/`brsapi`), call time, or probe detection pass once the attribute name is not written literally (INS-B4, INS-B5a, INS-B10c: rc 0, runtime open). That is insider-only.
- **The probe can be detected and its output suppressed:** the HOME prefix, `__main__.marker`, argv `-c`, and swapping `sys.stdout` after printing a correctly tagged fake. Detection cannot be prevented on the client side.
- **Use-site short-circuits and deletions are invisible to a value probe.** Static rules can only catch shapes. The product suite (`test_ai2_service`, `test_internal_scheduler`, `test_p3_80_local_closure`) is the effective control, which is why it must stay a required check.
- **Environment dependency:** every engineer and agent needs the project venv (`PYTHON`), and historic commits cannot always be probed with today's venv (R2-14).
- **Fast-forward merges run no hook.** Forged local tracking refs can hide commits from pre-push (P3).
- **Secret scanning is pattern-based:** split, base64-encoded or otherwise encoded tokens are out of scope (S1, S2).

**Not verified:** Windows / Git-for-Windows hook behaviour; real GitHub Actions execution (simulated locally); full product test suite against every bypass (only B2-del and B1-or-True were checked); the repository's allowed merge methods (not readable with a pull-only token).
