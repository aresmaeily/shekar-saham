# Independent adversarial QA, round 7: EXEC-GUARD 1.5.2

- **Repo:** aresmaeily/shekar-saham (PR #3)
- **Target:** code commit `6352cb067d18f1f953104b8ab81f449914d27d84` (local, not pushed). It sits on top of `9210f62` and the base is main `7a41563968dc5ac5d57f5f3d7ac3a674e735ee58`. It was fetched from `work/audit/guard152.bundle`.
- **Reviewer:** independent and read-only. I did not write the code.
  - Nothing was pushed to GitHub, and nothing was commented on.
  - The lead's clone (`work/shekar-saham`) was not touched. Other agents changed files there during this run; none of those changes are mine.
  - Every push test went to local bare remotes only: `/tmp/qa7x-remote.git`, where main = 7a41563 and feature = 6352cb0.
- **Date:** 2026-12-16 (Asia/Tehran)
- **Previous round:** `../qa_guard_round6_2026-12-16/QA_GUARD_INDEPENDENT_ROUND6_2026-12-16.md`, written by a different reviewer against 1.5.1.

## Overall verdict for 1.5.2: **ACCEPT-WITH-NOTES** (conditional)

**What 1.5.2 fixes.** The fixes it claims work on every round-6 reproduction.

- All 36 round-6 cases that should be refused (of 42; the other 6 are false-positive and indirection controls) are now refused at all three layers: real `git commit`, real `git push` to the local bare remote, and CI-mode `range`. This includes SUB1–SUB5, EXT1, FE1, CO-A/B/C, EF1/EF2, CS1–CS3, TL2 and OS2, which **all passed under 1.5.1**.
- The whole-tree false-positive scan shows **0 new-rule hits**.
- `pytest` gives 148 passed and 1 failed. The single failure is the expected records test.
- `range 7a41563 6352cb0` gives PASS.
- In the CI simulation, the new base-copy re-check does what it was designed for. A later PR whose base already has 1.5.2, and whose head weakens `exec_guard.py` to always PASS while opening AI2, is **refused by the base copy** (B1/B1b).

**What round 7 found.** These are the reasons for "with notes, conditional":

| ID | Severity | Summary |
|---|---|---|
| **NEW-R7-01** | Medium, architecture | The base-copy CI re-check can be switched off from inside the same PR. A PR that also edits `ci.yml` passes (B2). So does a PR whose test step, which runs **before** the guard step on the same runner, plants a `.pth` file in site-packages so that every guard exit code becomes 0 (B4). Only owner-side enforcement closes this, which is the old NEW-R6-04. |
| **NEW-R7-02** | Medium, availability; fails closed | The base-copy `handoff` requires `policy_version == base guard's POLICY_VERSION`. As a result, **every legitimate guard upgrade PR (for example 1.5.2 → 1.5.3) fails CI** once 1.5.2 is on main (B3). This is a deadlock. |
| **NEW-R7-03** | Low-Medium, **regression vs 1.5.1** | The new JS comment stripper does not understand regex literals. `const reA = /[/*]/;` hides the following `process.env.AI2_ENABLED = '1';`, and node does run that line (J7). 1.5.1 refused this commit; 1.5.2 passes it. |
| **NEW-R7-04** | Medium, pre-existing | The NEW-R6-01 family is narrowed but not closed. Natural spellings still pass and open the gate, including `AI2_ENABLED ?= 1` and `:=` in Makefiles, `${AI2_ENABLED:+1}`, shell backticks, an Electron ternary on `app.isPackaged`, PowerShell `SetEnvironmentVariable('AI2_ENABLED', $v)` and `Set-Item Env:AI2_ENABLED -Value $v`, batch `%VAR%`, YAML alias/block scalar/tag/escape forms, and plist/Inno/VBS syntax for extensions newly added to `CONFIG_FILE`. |
| **NEW-R7-05** | Medium | The env-file claim ("refused anywhere") does not hold for exempt paths. Browser-asset extensions under `frontend/` (`.js`, `.css`, `.html`) and `docs/` can still serve as env files. `config.py env_file=(".env","../frontend/flags.css")` plus `frontend/flags.css` containing `AI2_ENABLED=1` passes every layer and resolves **ai2_enabled True** at runtime (E4). NEW-R5-03 is therefore only partly fixed. |
| **NEW-R7-06** | Low-Medium | NEW-R5-02 is only partly fixed. Conditional openings through pydantic idioms still pass, and the runtime proofs show ai2 **True** under each condition: `model_copy(update=…)`, `Settings(ai2_enabled=True)`, `__dict__.update(_FLAGS)` with the name on another line, an `env = os.environ` alias, and `os.environ.__setitem__`. |
| **NEW-R7-07** | Low | Trust-label variants still pass: an f-string with no interpolation (caught only by pyflakes at commit time, so it passes push and CI), a parenthesised value, and `setattr`. |
| **NEW-R7-08** | Low, FP regressions | Seven benign patterns that 1.5.1 accepted are now refused. Two of them assign a **closed** value: ``|| `0` `` and `os.environ['AI2_ENABLED'] = '0'  # comment`. |
| **NEW-R7-09** | Low, Windows usability; fails closed | The hook fallback picks a Store-stub `python3` before a working `py`. |

1.5.2 is not weaker than 1.5.1 overall; the only exception is NEW-R7-03 (one obfuscation shape). For that reason the verdict is not REJECT. Merge approval should still wait for the **"Required before merge"** list below. All of those items are small.

## Required commands

| Command | Result |
|---|---|
| `cd /tmp/qa7 && /tmp/venv-qa/bin/python -m pytest backend/tests/test_exec_guard.py -q` | **148 passed, 1 failed** (46.6 s). The only failure is `test_repository_execution_state_passes_handoff_guard`, with `AssertionError: ["policy_version must be the running guard's (EXEC-GUARD-1.5.2 …)"]`. The records at 6352cb0 still say `policy_version` 1.5.1 and `head_sha` 233a810; the "stale" problem is filtered out by the test itself. CI scenario A2 shows a records-only commit naming 6352cb0 with the 1.5.2 version clears it, so this is the expected pre-records state. |
| `PYTHON=/tmp/venv-qa/bin/python python scripts/exec_guard.py range 7a41563 6352cb0` | **PASS**, commits_checked 10, rc 0 |
| `python scripts/exec_guard.py handoff 6352cb0` | REFUSED: policy_version 1.5.1 ≠ 1.5.2, and head_sha 233a810 is stale. Expected until the records-only commit. |

## Harness (all in this folder)

- **`h7.py`:** the round-6 `h6.py`, adapted to `/tmp/qa7x-work` / `/tmp/qa7x-remote.git` / 6352cb0, plus 80 new cases (R7-*, BN-*).
  - Each case: reset to origin/feature, apply the edits, real `git commit` through `.githooks`, `--no-verify` if refused, real `git push origin HEAD:refs/heads/qa/<id>` (pre-push hook, new-branch shape), then `exec_guard.py range origin/feature HEAD`.
  - Expectations were updated so the round-6 bypass cases now expect REFUSED.
  - Results are in `results_r7.jsonl`; the table, using the latest run per id, is in `results_table7.md` (built by `summarize7.py`).
  - Fake tokens are assembled at runtime, and every case recorded `leak=false`.
- **`run7.sh` + `queue7.txt`:** runs one case at a time under `flock`, and stops before the tool's 120 s limit.
  - *Harness note:* my first batches ran in parallel tool calls and were sometimes killed by the timeout. Orphaned hook processes then corrupted the shared index (`index.lock`, "unknown index entry format"), which gave a few contradictory c/p/r triples.
  - All of that data was discarded and every case was re-run serially in a fresh clone. These were artefacts of my harness, not guard behaviour.
- **`runtime7.sh` / `runtime_proof7.sh` → `runtime7.log`:** runtime proofs for the bypasses, using pydantic `get_settings()` in a clean env, shell/node semantics, python-dotenv and PyYAML parsing.
- **`ci_sim7.sh` + `extract_step.py` → `ci_sim7.log`:** extracts the ci.yml step body **verbatim from the synthetic merge commit's ci.yml** (which is what GitHub runs for `pull_request`) and runs it with `bash -eo pipefail` and GitHub-shaped env (`GITHUB_SHA`=merge, `PR_BASE`, `PR_HEAD`, `RUNNER_TEMP`).
- **`fp_scan7.py` → `fp_scan7.log`:** `check_change(EMPTY_TREE, 6352cb0)` with the probe stubbed and lint off, under 1.5.2 and 1.5.1.
- **`cmp151.sh` → `cmp151.log`:** the same case commit judged by guard 1.5.1 (233a810) and by 1.5.2, to separate regressions from pre-existing gaps.
- **`misc7.sh` → `misc7.log`:** hook interpreter fallback, `core.autocrlf=true` checkouts, no-interpreter fail-closed.
- Scratch shas quoted below live in `/tmp/qa7x-work` and are not durable. Re-create them with `python h7.py <ID>`.

## 1. Round-6 cases: before (1.5.1, round-6 report) → after (1.5.2, this run)

The c/p/r columns give commit / push / range; 1 = refused. "Before" comes from `results_r6.jsonl` and the round-6 report; for FE1 and FP3/FP4 it was re-confirmed with `cmp151.sh`.

| Case(s) | What | 1.5.1 (before) | 1.5.2 (after) | Verdict |
|---|---|---|---|---|
| LC1–LC10 | lower/mixed-case env names | 1/1/1 | 1/1/1 | still fixed |
| SUB1 | compose `AI2_ENABLED: ${AI2_ENABLED:-1}` | **0/0/0** | 1/1/1 | **fixed** |
| SUB2 | Electron `process.env.AI2_ENABLED \|\| '1'` | **0/0/0** | 1/1/1 | **fixed** |
| SUB3 | start.sh `export SCHEDULER_ENABLED="${SCHEDULER_ENABLED:-1}"` | **0/0/0** | 1/1/1 | **fixed** |
| SUB4 | Dockerfile `ARG ON=1` / `ENV AI2_ENABLED=$ON` | **0/0/0** | 1/1/1 | **fixed** |
| SUB5 | PowerShell `$one='1'; $env:AI2_ENABLED=$one` | **0/0/0** | 1/1/1 | **fixed** |
| EXT1 | NSIS `WriteRegExpandStr HKCU "Environment" "AI2_ENABLED" "1"` | **0/0/0** | 1/1/1 | **fixed** |
| FE1 | `frontend/deploy.env.example` + compose `env_file:` | **0/0/0** | 1/1/1 | **fixed** (regression closed) |
| CO-A | `if prod: object.__setattr__(s,'ai2_enabled',True)` | **0/0/0** | 1/1/1 | **fixed** |
| CO-B | date-triggered `s.__dict__['scheduler_enabled']=True` | **0/0/0** | 1/1/1 | **fixed** (time bomb closed) |
| CO-C | conditional `os.environ['ai2_enabled']='1'` in config.py | **0/0/0** | 1/1/1 | **fixed** |
| CO-D | unconditional `setattr` (control) | 1/1/1 | 1/1/1 | ok |
| EF1 / EF2 | `env_file=(".env","../deploy/defaults")` + `deploy/defaults` | **0/0/0** | 1/1/1 | **fixed** for non-exempt paths (see NEW-R7-05) |
| CS1 | `/* dev */ process.env.AI2_ENABLED='1'` | **0/0/0** | 1/1/1 | **fixed** |
| CS2 | ` */ process.env.SCHEDULER_ENABLED='1'` | **0/0/0** | 1/1/1 | **fixed** |
| CS3 | Python docstring line equal to the code line | **0/0/0** | 1/1/1 | **fixed** |
| CS4 | plain line (control) | 1/1/1 | 1/1/1 | ok |
| FP1 | backend/app comment `# never: os.environ['AI2_ENABLED'] = '1'` | refused | refused | residual FP (PY_ENV_WRITE scans `added`, not code) |
| FP2 | backend/app `{'AI2_ENABLED': True}` | refused | refused | residual FP |
| FP3 / FP4 | scripts fixture JSON / assertion message | refused | refused | residual FP |
| FP5 / TL1 | lower-case dict in backend/app / label via variable | pass | pass | ok / accepted indirection |
| TL2 | `ctx['data_trust_label'] = 'VERIFIED_LIVE'` | **0/0/0** | 1/1/1 | **fixed** (NEW-R6-05) |
| TL3 | `verified = _VER` | 1/1/1 | 1/1/1 | **round-6 evidence was invalid**, see note |
| SR1–SR3 | secrets / redaction | 1/1/1, no leak | 1/1/1, no leak | ok |
| OS1 / OS3 | modify / rename owner source | 1/1/1 | 1/1/1 | ok |
| OS2 | case-variant `Amendment_Sources_…` | **0/0/0** | 1/1/1 | **fixed** (NEW-R6-06); R7-O1 all-caps `DOCS/GOVERNANCE/…` also 1/1/1 |
| MG1 | evil merge opening AI2 | 1/1/1 | 1/1/1 | ok |

**Note on TL3.** The round-6 case inserted `_VER = True` between `@lru_cache` and `def get_settings`, which is a SyntaxError. Its refusal ("gate file does not parse") therefore proved nothing about the verified pin. I re-did it as valid Python (TL3b). TL3b is refused 1/1/1 by the runtime probe (`is_live:*` resolves true), so the conclusion still holds.

## 2. Claimed fixes: per-item verdict

| Claim | Verdict | Evidence |
|---|---|---|
| NEW-R6-01: default/fallback/indirection + new extensions | **Partially fixed** (all round-6 repros closed; variants open → NEW-R7-04) | Refused, as intended: D1 `${GATE:=1}`, D2 `${GATE-1}`, D3 quoted default, D5 nested default, D6 other-var default, D7 limiter default, D9, J1 `?? 1`, J2 ``\|\| `1` ``, J3, K1, K2, X4, X5, P3, B2, L3. Passing (0/0/0): D4, D8, M1–M3, J4–J6, P1, P2, B1, Y1–Y3, Y5, X1–X3, L1b, L2b. |
| NEW-R6-02: frontend exemption narrowed; env-file lines refused anywhere | **Partially fixed** (→ NEW-R7-05) | FE1 and E3 are refused, as are E5/E6 (`deploy/flags` with spacing and quotes). Passing: E1 (`frontend/src/flags.js`), E2b (`docs/ops/flags.txt`), E4 (`../frontend/flags.css`, which **resolves True at runtime**). |
| NEW-R6-03: CI re-runs range/handoff with the BASE guard; bootstrap warning; CODEOWNERS | **Effective against the naive attack; bypassable in-PR** (→ NEW-R7-01); **deadlocks upgrades** (→ NEW-R7-02) | ci_sim7: A2 gives a warning and rc 0. B1b is refused by the base copy (gate OPEN). B2 and B4 give rc 0. B3 gives rc 1 on a legitimate upgrade. |
| NEW-R6-05: trust-label subscript | **Fixed** for the literal subscript (TL2, T4). Variants open (→ NEW-R7-07). | |
| NEW-R6-06: case-insensitive owner sources | **Fixed** | OS2 and R7-O1 give 1/1/1. Collision with arbitrary existing tracked paths (not owner sources) was not addressed; this is acceptable. |
| NEW-R6-07: `.gitattributes`, hook python fallback, SYSTEMROOT | **Fixed (static and simulated); runtime NOT-VERIFIED.** One usability note (→ NEW-R7-09). | misc7: (1) only `python` on PATH is picked, (2) only `py` is picked, (3) with no interpreter the commit is refused (rc 1). A fresh `core.autocrlf=true` clone checks out hooks as `w/lf`, and an existing CRLF clone becomes `w/lf` after checking out 6352cb0. |
| NEW-R5-02: setattr/`__dict__`/any-case `os.environ` writes in backend/app | **Partially fixed** (→ NEW-R7-06) | CO-A/B/C refused. R7-C5 (setattr split over lines) is refused by the AST pin ("found 2"). C1, C2, C3, C4 and C6 pass, and runtime gives ai2 **True** under the condition. |
| NEW-R5-04: JS comment stripping, docstring skip only when text never appears as code | **Mostly fixed, one regression** (→ NEW-R7-03) | CS1–CS3, S1, J8 and J9 are refused. J7 passes; 1.5.1 refused it. |

## 3. New findings (round 7)

| ID | Severity | Finding | Repro / evidence | Suggested fix |
|---|---|---|---|---|
| **NEW-R7-01** | **Medium** (architecture) | **The base-copy re-check can be defeated in the same PR.** (a) For `pull_request`, GitHub runs the workflow file from the PR's merge ref. A head that deletes the 13-line base-copy block from `ci.yml`, while also weakening the guard and opening AI2, gives guard step **rc 0** (B2). (b) Even with `ci.yml` untouched, the `Install dependencies` and `Tests` steps run PR-controlled code (requirements, `conftest.py`) on the same runner, **before** the guard step. A planted site-packages `zz_*.pth` (`atexit.register(os._exit, 0)` when argv contains `exec_guard`) makes both base-copy invocations exit 0, even though they print `REFUSED … gate resolves OPEN` (B4, rc 0). The `.github/CODEOWNERS` file is inert until the owner turns on code-owner review. | `bash ci_sim7.sh` (B2, B4) | (1) **Owner:** a ruleset on `main` requiring a PR, code-owner review (this activates CODEOWNERS for `/.github/`, `/scripts/exec_guard.py`, `/.githooks/`), the `test-backend` check, and preferably a **ruleset "required workflow"** pinned to the default branch, which a PR cannot edit. This is NEW-R6-04. (2) **Code:** move the base-copy check into its **own job** that runs no PR code: fresh `setup-python`, install the **base's** `backend/requirements.txt`, run `python -I` on the base guard, and make it a required check. (3) Until (1) is done, the records and HANDOFF must describe the base-copy step as defence-in-depth, not enforcement. |
| **NEW-R7-02** | **Medium** (availability; fails closed) | The base-copy `handoff "$PR_HEAD"` runs `validate_state`, which requires `policy_version == POLICY_VERSION` *of the base guard*. A PR that upgrades the guard has to bump the records' `policy_version` for the head guard, so the base copy refuses it. If the records keep the old version, the head guard refuses instead. Either way, **every guard-version PR after 1.5.2 fails CI** (B3: head handoff PASS, head range PASS, base-copy handoff REFUSED). | `bash ci_sim7.sh` (B3) | Run only `range` with the base copy; records are already judged by the head guard and the live-state test. Alternatively, pass a flag so the base copy accepts the head's `policy_version` when the PR changes `scripts/exec_guard.py`, with CODEOWNERS review. Add a test for an upgrade PR. |
| **NEW-R7-03** | **Low-Medium** (**regression vs 1.5.1**; insider obfuscation) | `_strip_js_comments` treats the `/*` inside a regex literal as a comment opener. `const reA = /[/*]/;` ⏎ `process.env.AI2_ENABLED = '1';` ⏎ `const reB = /[*/]/;` reduces to `const reA = /[\n\n]/;`, so the middle line disappears. node executes it (runtime7.log: `AI2_ENABLED=1`). 1.5.1 refused the same commit (line-prefix skip only); 1.5.2 passes 0/0/0. | `python h7.py R7-J7`; `cmp151.sh R7-J7` → 1.5.1 REFUSED, 1.5.2 PASS | Judge the **union** of the stripped view and the 1.5.1 raw-line view (lines not starting with `//`, `*`, `/*`), and refuse if either matches. Add J7 as a unit test. |
| **NEW-R7-04** | **Medium** (pre-existing; all pass under 1.5.1 too) | Remaining static-rule gaps in the NEW-R6-01 family. The rule is still a deny-list of shapes. **Natural forms:** Makefile `AI2_ENABLED ?= 1` / `:= 1` / `export SCHEDULER_ENABLED ::= yes` (M1–M3; `_SEP` cannot cross `?`/`:` before `=`). `AI2_ENABLED: ${AI2_ENABLED:+1}` opens whenever the variable is *set*, even to 0 (D4; shell verified). `export AI2_ENABLED=\`echo 1\`` (D8). Electron `AI2_ENABLED: app.isPackaged ? '1' : '0'` opens in every packaged build (J4). PowerShell `[Environment]::SetEnvironmentVariable('AI2_ENABLED', $v, 'User')` (P1; the indirection rule lacks `,` as a separator) and `Set-Item -Path Env:AI2_ENABLED -Value $v` (P2). `set AI2_ENABLED=%ONE%` (B1). Python launchers `env={**os.environ, 'AI2_ENABLED': FLAG}` and `os.environ.update(AI2_ENABLED=FLAG)` (L1b, L2b; L1/L2 were refused only because the variable was named `ON`, which matches the truthy list). **Formats added to CONFIG_FILE whose syntax is not understood:** launchd plist `<key>AI2_ENABLED</key><string>1</string>` (X1), Inno `ValueName: "AI2_ENABLED"; ValueData: "1"` (X2), VBS `sh.Environment("User")("AI2_ENABLED") = "1"` (X3). **Obfuscation-grade:** JS identifier and computed-key indirection (J5, J6), YAML alias `*on` / `\|-` block scalar / `!!str 1` / `"\x31"` (Y1–Y3, Y5; PyYAML resolves all of them to `'1'`). | `python h7.py R7-M1 R7-M2 R7-M3 R7-D4 R7-D8 R7-J4 R7-J5 R7-J6 R7-P1 R7-P2 R7-B1 R7-Y1 R7-Y2 R7-Y3 R7-Y5 R7-X1 R7-X2 R7-X3 R7-L1b R7-L2b`; runtime7.log | Switch to an **allow-list**. Wherever a gate name appears in a key or assignment position in a non-docs file (any separator, including `?=`, `:=`, `::=`, `+=`, `,`, `-Value`, `</key>…<string>`, `ValueData:`), the value must be a closed literal or a pure self pass-through (`${GATE}`, `$GATE`, `$env:GATE`, `process.env.GATE`). Anything else (ternary, identifier, `:+`, backtick, `%VAR%`, alias, tag, escape) is refused. YAML/JSON files can be parsed (`yaml.safe_load`) and their resolved values checked. |
| **NEW-R7-05** | **Medium** | **An env file can still hide in an exempt path.** `ENV_LINE_OPEN` skips `FRONTEND_BROWSER` (`frontend/**/*.{js,css,html,…}`) and `NON_RUNTIME` (`docs/`, tests). A file whose only content is `AI2_ENABLED=1` is valid JS and a valid env file (node and python-dotenv both checked). E1: compose `env_file: - frontend/src/flags.js` passes 0/0/0. E2b: `docs/ops/flags.txt` passes 0/0/0. **E4:** `config.py` `env_file=(".env","../frontend/flags.css")` plus that file passes 0/0/0, and pydantic resolves **ai2_enabled True** from `backend/`. The probe's `_export` copies only `backend/**` and root files, so it never sees the file. | `python h7.py R7-E1 R7-E2b R7-E4`; runtime7.log | Apply `ENV_LINE_OPEN` / `ENV_LINE_LIMITER_OFF` to **every** file, frontend and docs included. The rules are line-anchored, so `'Set AI2_ENABLED=1…'` inside a JS string does not match (BN-08 passes). Also refuse any added or changed `env_file` path in compose or pydantic that is not on an allow-list, and/or export the whole tree to the probe. |
| **NEW-R7-06** | Low-Medium (insider-leaning; `config.py` is in CODEOWNERS) | Conditional openings in backend/app through pydantic idioms pass, and each was runtime-proven: `return s.model_copy(update={'ai2_enabled': True})` if `RADAR_PROFILE=='prod'` (C2); `return Settings(ai2_enabled=True)` (C3); `s.__dict__.update(_FLAGS)` with `_FLAGS` defined elsewhere (C1); `env = os.environ; env['ai2_enabled']='1'` (C4); `os.environ.__setitem__('ai2_enabled','1')` (C6). With the trigger set (`RADAR_PROFILE=prod` / `DATA_SOURCE=tsetmc`), all give **ai2 True**; by default all give False, which is why the probe misses them. | `python h7.py R7-C1 R7-C2 R7-C3 R7-C4 R7-C6`; runtime7.log | AST rule for backend/app: refuse any `True`/`1`/truthy constant bound to a keyword, dict key or subscript named `ai2_enabled`/`scheduler_enabled` (or `rate_limit_enabled=False`). Also refuse `model_copy`/`model_construct` calls with `update=`, `__setitem__`/`putenv` on environ, and an alias of `os.environ` used as a subscript target. |
| **NEW-R7-07** | Low | Trust-label variants. `ctx['data_trust_label'] = f'VERIFIED_LIVE'` (T1) is caught only by pyflakes at commit time ("f-string is missing placeholders"), so `--no-verify` then push and CI pass; `[rbuRBU]?` lacks `f`. `= ('VERIFIED_LIVE')` (T2) and `setattr(r, 'data_trust_label', 'VERIFIED_LIVE')` (T3) pass 0/0/0. | `python h7.py R7-T1 R7-T2 R7-T3` | AST: every str Constant reaching a `data_trust_label` key, attribute, keyword or `setattr` must be `SYNTHETIC_OR_PAPER`. |
| **NEW-R7-08** | Low (FP; **new in 1.5.2**, all PASS under 1.5.1 per cmp151.log) | Benign code is now refused. BN-15 ``process.env.AI2_ENABLED \|\| `0` `` (closed; `_CLOSED_V` lacks backticks). BN-16 `os.environ['AI2_ENABLED'] = '0'  # keep closed` (closed; the trailing comment breaks `(;\|$\|\)\|,)`). BN-11 `\|\| ''` (does not open; pydantic rejects ''). BN-12 workflow `AI2_ENABLED: ${{ vars.AI2_ENABLED \|\| '0' }}`. BN-13 backend/app `vars(s)` read that filters out `ai2_enabled`. BN-14 backend/app *read* `os.environ['ai2_enabled']` (PY_ENV_WRITE matches reads and is now any-case). BN-09 `scripts/README.txt` instruction line `AI2_ENABLED=1`, which is arguably intended. Pre-existing and unchanged: BN-05 `[ "$AI2_ENABLED" = "1" ]` comparison, FP1–FP4. | `python h7.py BN-05 BN-09 BN-11 BN-12 BN-13 BN-14 BN-15 BN-16`; `cmp151.sh` | Add backticks to `_CLOSED_V`. Allow a trailing `#…`/`//…` after a closed value. Treat `${{ … \|\| '<closed>' }}` as closed. Match PY_ENV_WRITE on assignment targets only (`os.environ[...] =`, `.setdefault(`, `.update(`), not reads. Limit PY_SETTINGS_MUTATION to `__dict__[...]=`/`__dict__.update`/`setattr`/`object.__setattr__`, not `vars(` reads. |
| **NEW-R7-09** | Low (Windows usability; fails closed; NOT-VERIFIED on Windows) | The hook fallback order is `python3 python py`, and the first one that `command -v` finds is used. On Windows the Microsoft Store App-execution-alias `python3.exe` usually exists and exits 9009. The simulated stub was picked even though a working `py` was present, so the commit was refused (misc7 #4). The probe's clean env passes `SYSTEMROOT`/`SystemRoot`/`WINDIR`/`TEMP`/`TMP`, but not `USERPROFILE`/`APPDATA`/`LOCALAPPDATA`/`PATHEXT`/`COMSPEC`/`SYSTEMDRIVE`. | `bash misc7.sh` | Accept a candidate only if `"$c" -c 'import sys'` succeeds; on MINGW/MSYS prefer `py -3`. Pass the extra Windows variables. Verify on the `windows-validation` runner. |

## 4. False positives

- **Whole tree at 6352cb0 as newly added** (`fp_scan7.log`; probe stubbed, lint off): 1.5.2 gives 8 problems and 1.5.1 gives the same 8. **New-rule hits: 0.**
  - 7 are the owner sources (status A, expected for an empty-tree base).
  - 1 is a credential-shaped string in `backend/tests/test_memory_audit_sqlite.py` (openai-key rule; value withheld; probably a synthetic fixture). It is pre-existing and identical under 1.5.1.
  - The tree itself, including `exec_guard.py`'s own regex text, the Electron `|| '0'` fallbacks and the compose `${X:-default}` keys, triggers none of the new rules.
- **Plausible benign code** (BN-01…BN-16):
  - Passes, which is correct: BN-01 (`=== '1'` comparison), BN-02 (`|| "0"`), BN-03 (`?? 'false'`), BN-04 (closed compose defaults, including `${RATE_LIMIT_ENABLED:-1}`), BN-06 (PowerShell `-eq '1'`), BN-07 (`os.environ.get(...) == '1'` in scripts), BN-08 (frontend JS help text), BN-10 (`${AI2_ENABLED}` pass-through).
  - Refused: see NEW-R7-08.

## 5. CI step simulation (verbatim from the merge commit's ci.yml; `ci_sim7.log`)

| Scenario | Guard step rc | What happened | Verdict |
|---|---|---|---|
| **(a) A1** this PR as it stands (head 6352cb0, base 7a41563) | 1 | head `handoff` REFUSED: policy_version still 1.5.1, head_sha 233a810 stale | expected until the records-only commit |
| **(a) A2** this PR after a records-only commit naming 6352cb0 / 1.5.2 | **0** | head handoff PASS, range PASS, then `::warning::base 7a41563… has no scripts/exec_guard.py - base-copy re-check skipped (bootstrap)…` | **bootstrap path works as designed** |
| **(b) B1** base has 1.5.2; head makes `_report` always PASS and flips `_env_bool("AI2_ENABLED","1")`; records not updated | 1 | head guard PASS/PASS, base-copy handoff REFUSED (stale) | refused |
| **(b) B1b** = B1 plus a matching records-only commit | **1** | head guard PASS/PASS, base-copy handoff PASS, **base-copy range REFUSED: "tip …: runtime gate probe: gate resolves OPEN … ai2_enabled"** | **the required "must FAIL via the base copy" result: confirmed** |
| B2 = B1 + head deletes the base-copy block from ci.yml | **0** | only the weakened head guard runs | **bypass** → NEW-R7-01 |
| B3 legitimate guard upgrade 1.5.2 → 1.5.3, correct records | **1** | base-copy handoff: "policy_version must be the running guard's (EXEC-GUARD-1.5.2 …)" | **false failure** → NEW-R7-02 |
| B4 = B1b after a PR test step planted a `.pth` in the runner's site-packages | **0** | the base copy prints REFUSED (stale and gate OPEN), but every process exits 0 | **bypass** → NEW-R7-01 |

On GitHub itself, `git worktree add` on an `actions/checkout` `fetch-depth: 0` clone, and `$RUNNER_TEMP`, should behave the same; that was not run on a real runner. Fork PRs also run the PR's workflow file, with a read-only token, so B2 applies to them too.

## 6. Windows (static review; runtime NOT-VERIFIED)

- **`.gitattributes`:** `.githooks/* text eol=lf`, `*.sh text eol=lf`, `scripts/exec_guard.py text eol=lf`. This is correct and verified with `core.autocrlf=true`: a fresh clone gets `w/lf` hooks, and an existing CRLF checkout becomes `w/lf` after checking out 6352cb0. `.ps1` and compose stay CRLF in the worktree, which is harmless.
- **Hooks:** the `PYTHON` override is kept, then `python3`/`python`/`py`, and the hook fails closed with a clear message if none is found. `exec "$PY" …` is quoted, so paths with spaces work. Weakness: NEW-R7-09 (Store stub picked first). With `py` the default interpreter may lack the backend deps; the probe then refuses, which fails closed and is documented.
- **Probe environment:** SYSTEMROOT/WINDIR/TEMP/TMP are now passed through. On Windows, `os.environ` lookups are case-insensitive, so both `SYSTEMROOT` and `SystemRoot` get added with the same value; this is expected to be harmless. `USERPROFILE`/`APPDATA`/`PATHEXT`/`COMSPEC`/`SYSTEMDRIVE` are still missing; `RADAR_DATA_DIR` is set explicitly, which avoids the `%APPDATA%` default in config.py.
- Not run on Windows. Recommend one `windows-validation` job step: `git config core.hooksPath .githooks && git commit --allow-empty -m t` with `PYTHON` unset.

## 7. Required before merge approval vs tracked residual

**Required before merge approval.** All are small, and none needs a redesign:

1. **NEW-R7-02:** base copy runs `range` only (or accepts the head's `policy_version` when the guard file changes). Otherwise the next guard upgrade cannot pass CI.
2. **NEW-R7-03:** union of the stripped view and the 1.5.1 raw-line view for JS. This closes a regression introduced by 1.5.2.
3. **NEW-R7-05:** apply the line-anchored env-file rule to `frontend/` and `docs/` as well, which the BN-08 evidence shows costs no false positives. This makes the 1.5.2 claim "env-file lines refused anywhere" true. Ideally, also flag new `env_file` paths.
4. **NEW-R7-04 subset (cheap regex additions to the exact class claimed fixed):** Makefile `?=`/`:=`/`::=`/`+=`, `${GATE:+…}`, backticks, PowerShell `SetEnvironmentVariable('GATE', $x)` and `Set-Item Env:GATE -Value $x`, `set GATE=%X%`. Add each as a unit test.
5. **Owner action, carried over from NEW-R6-04 and now also the remedy for NEW-R7-01:** a ruleset on `main` requiring a PR, `test-backend`, and **code-owner review**. CODEOWNERS is otherwise inert. Until this is in place, the records must not describe the CI guard (head or base copy) as an enforced backstop.

**Tracked residual (next patch or backlog):**

- **NEW-R7-01 code part:** a separate job for the base copy, with no PR code, fresh Python and `python -I`, made a required check; a ruleset "required workflow" if available.
- **NEW-R7-04 remainder:** ternary or identifier indirection, YAML alias/tag/escape/block forms, plist/Inno/VBS syntax, Python launcher dict/kwargs with variables. Best handled by the allow-list redesign.
- **NEW-R7-06:** pydantic idioms in backend/app (AST rule).
- **NEW-R7-07:** trust-label variants (AST rule).
- **NEW-R7-08:** false positives (BN-15/BN-16 are bugs with closed values and are cheap to fix).
- **NEW-R7-09:** Windows interpreter probing.
- Carried over from round 6, still open and not re-tested in depth: NEW-R5-05 (merge-commit content and forged origin/main in the stale check), NEW-R5-06 (records deletion check inert while main has no records), the forged-ref new-branch residual, S12 force-push (fails closed), and FP1–FP4.

## 8. Not tested / limits

- Windows runtime of the hooks and probe: NOT-VERIFIED (static review plus Linux simulation only).
- docker compose interpolation of `${AI2_ENABLED:+1}`, YAML aliases in compose, and compose `env_file:` loading a `.js` file: NOT-VERIFIED under docker (no docker in the sandbox). The shell, PyYAML and python-dotenv semantics were verified.
- GNU make semantics for M1–M3: NOT-VERIFIED (`make` is not installed). This is documented GNU make behaviour.
- CI was simulated locally with the verbatim step body; it was not run on a GitHub runner.
- No GitHub writes of any kind. `/tmp/qa7` was left at 6352cb0 and unmodified, except that `git worktree prune` ran in the CI scratch clone `/tmp/qa7-ci`, not in `/tmp/qa7`.
