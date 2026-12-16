# Independent adversarial QA, round 6: EXEC-GUARD 1.5.1

- **Repo:** aresmaeily/shekar-saham, PR #3
- **Code commit:** 233a810104bdd3c380f383e14c044ae21a3cb543
- **PR head:** 9210f62f8ba66e5429d9786e7a03d869aa7880e0
- **Base (main):** 7a41563968dc5ac5d57f5f3d7ac3a674e735ee58
- **Reviewer:** independent, read-only. Nothing was pushed to GitHub, commented or opened. Every push test went to a local bare repo, `/tmp/qa6-remote.git` (main = 7a41563, feature = 9210f62).
- **Date:** 2026-12-16 (Asia/Tehran)

## Overall verdict: **ACCEPT-WITH-NOTES** (the NEW-R5-01 fix itself: **ACCEPT**)

1.5.1 does what it says. All 10 lower-case and mixed-case gate-opening cases are refused at all three layers: real `git commit`, real `git push` to the local bare remote, and CI-mode `range`. The same commits pass under 1.5.0, so the fix is effective. The 123 unit tests pass. `range 7a41563..9210f62` and `handoff` return PASS, which matches the live CI run on 9210f62 (`test-backend` job 153624631502: PR_BASE=7a41563, PR_HEAD=9210f62, handoff PASS, range PASS, 9 commits).

Round 6 found three findings rated Medium (NEW-R6-01, NEW-R6-03, NEW-R6-04) and four rated Low (NEW-R6-02, -05, -06, -07):

- **One Medium is a pre-existing static-rule gap (NEW-R6-01).** Gate openings written with the repo's own default-value idioms pass every layer and open the gate at runtime. Examples: compose `AI2_ENABLED: ${AI2_ENABLED:-1}`, and a one-character flip in Electron `process.env.AI2_ENABLED || '1'`.
- **One Low regression comes from this patch (NEW-R6-02).** The new `frontend/` exemption lets a gate-opening env file live under `frontend/` and be wired in through compose `env_file:`. 1.5.0 refused this case; 1.5.1 passes it.
- **Two Medium governance and architecture findings sit outside the regexes:**
  - **NEW-R6-03:** CI runs the PR's own copy of `scripts/exec_guard.py`, so a PR can weaken the guard and open a gate in the same change, and still pass CI.
  - **NEW-R6-04:** `main` has no branch protection and no required checks (verified through the GitHub API today), so the CI re-check is advisory only.

None of these makes 1.5.1 weaker than 1.5.0, except NEW-R6-02 (Low, one-line fix). For that reason the verdict is ACCEPT-WITH-NOTES and not REJECT. The fixes and owner actions listed under "Minimum fixes" below are required before the guard can be described as a server-side backstop.

## Required commands

| Command | Result |
|---|---|
| `cd /tmp/qa6 && /tmp/venv-qa/bin/python -m pytest backend/tests/test_exec_guard.py -q` | **123 passed** (48 s), including the 9 new `test_NEW_R5_01_lowercase_env_names_outside_app_python` cases |
| `PYTHON=/tmp/venv-qa/bin/python python scripts/exec_guard.py range 7a41563 9210f62` | **PASS**, commits_checked 9, rc 0 |
| `python scripts/exec_guard.py handoff` and `handoff 9210f62` | **PASS**, 34 tasks, rc 0 |
| Live CI cross-check (GitHub API check-runs on 9210f62) | test-backend, build-docker, windows-validation, build-installer: all success. The guard step log shows the same PASS/PASS. |

## Harness (all files in this folder)

- **`h6.py`:** per-case harness. Each case resets `/tmp/qa6-work-a` (a clone of the bare remote, `core.hooksPath .githooks`, `PYTHON=/tmp/venv-qa/bin/python`) to origin/feature, applies the edits, then runs:
  1. real `git commit` (hooks);
  2. if the commit was refused, `--no-verify` and then real `git push origin HEAD:refs/heads/qa/<id>` (pre-push hook);
  3. `exec_guard.py range origin/feature HEAD` (CI mode).

  Results are in `results_r6.jsonl`; fake tokens in that file are replaced by `<FAKE_GH>` and `<FAKE_AWS>`. Reproduce with `python h6.py <ID>`.
- **`runtime_proof.sh <sha> backend [ENV=VAL]`:** exports a case commit and resolves `get_settings()` in a clean environment.
- **`misc6.sh` → `misc6.log`:** 1.5.0-vs-1.5.1 regression check, forged tracking refs, `--no-verify`, stale records, fail-closed.
- **`ci_sim6.sh` → `ci_sim6.log`:** the ci.yml step body, extracted verbatim and run on GitHub event shapes S1–S15.
- **`fp_inventory6.py`:** checks the existing tree against the new any-case rules.

## Per-finding table

The `c/p/r` column gives the return codes for commit / push / range; 1 means refused.

| # | ID | Severity | Verdict | Evidence command | Result |
|---|---|---|---|---|---|
| 1 | **NEW-R5-01** lower/mixed-case env names | was Medium | **ACCEPT (fixed)** | `python h6.py LC1 LC2 LC3 LC4 LC5 LC6 LC7 LC8 LC9 LC10` | 10/10 refused at commit, push and range (c/p/r 1/1/1). Cases: compose map `ai2_enabled: "1"`, compose list `- Rate_Limit_Enabled=off`, Dockerfile `ENV Ai2_Enabled=true`, `.env.example scheduler_enabled=yes`, Electron `ai2_enabled: '1'`, systemd `Environment=ai2_enabled=1`, Makefile `Scheduler_Enabled=on`, start.sh `export ai2_enabled=1`, PowerShell `$env:ai2_enabled = '1'`, Python launcher `os.environ['rate_limit_enabled']='false'`. Control: LC1 under 1.5.0 gives PASS. Runtime: pydantic resolves `ai2_enabled=1` and `Ai2_Enabled=true` as **True**. |
| 1b | New bypasses of the same rule | **Medium** | see **NEW-R6-01** | `python h6.py SUB1 SUB2 SUB3 SUB4 SUB5 EXT1` | 6/6 **pass** (c/p/r 0/0/0) under both 1.5.0 and 1.5.1 |
| 2 | NEW-R5-02 conditional openings in config.py | Low (insider-leaning; one case is a near-term time bomb) | **Still open** (residual, as recorded) | `python h6.py CO-A CO-B CO-C CO-D` | CO-A (`if RADAR_PROFILE=='prod': object.__setattr__(s,'ai2_enabled',True)`), CO-B (`if date.year>=2027: s.__dict__['scheduler_enabled']=True`) and CO-C (`if DATA_SOURCE=='tsetmc': os.environ['ai2_enabled']='1'`, lower-case inside backend/app) all **pass** (0/0/0). Runtime check (`runtime_proof.sh`): CO-A with RADAR_PROFILE=prod gives ai2 **True**; CO-C with DATA_SOURCE=tsetmc gives ai2 **True**. CO-B would open from 2027-01-01, 16 days from now. Control CO-D (unconditional builtin `setattr`) is refused by the probe (1/1/1). |
| 3 | NEW-R5-03 env_file outside the exported tree | Low | **Still open** | `python h6.py EF1 EF2` | `env_file=(".env","../deploy/defaults")` plus `deploy/defaults` with `AI2_ENABLED=1` (EF1) or `ai2_enabled=1` (EF2), in **one** commit: **pass** (0/0/0). Runtime from `backend/`: ai2 **True**, scheduler **True** (EF1); ai2 **True** (EF2). `_export` still copies only `backend/**` and root files. |
| 4 | NEW-R5-04 comment and docstring stripping | Low (insider) | **Still open** | `python h6.py CS1 CS2 CS3 CS4` | CS1 `/* dev */ process.env.AI2_ENABLED = '1';`, CS2 `*/ process.env.SCHEDULER_ENABLED = '1';` and CS3 (a Python docstring line identical to the real code line) all **pass**. Control CS4 (plain line) is refused. |
| 5 | NEW-R5-05 merge-commit changes and stale records | Low | **Still open** (with one improvement) | misc6.sh "NEW-R5-05"; ci_sim6 S4e; manual Update-branch evil merge | A merge commit that edits `backend/app/main.py` is **not** seen by the stale check: `handoff` gives PASS (local) and CI S4e gives PASS. If origin/main is forged locally to cover a code commit, handoff gives PASS (b1); with the honest ref it is REFUSED (b0). A merge commit that **opens a gate** is still refused by `range` and push, because it is diffed against each parent (MG1 1/1/1). |
| 6 | NEW-R5-06 CI records deletion or rename | Low | **Still open** | ci_sim6 S10, S10b | A PR that deletes or renames `EXECUTION_STATE.json` gives guard step **rc 0** and the live-state test is **skipped**. main 7a41563 still has no records file, so the deletion check is inert. |
| 7 | NEW-R5-07 false positives | Low (FP) | **Still open, plus 2 new FPs** | `python h6.py FP1 FP2 FP3 FP4 FP5`; `python fp_inventory6.py` | FP1 (a backend/app *comment* `# never: os.environ['AI2_ENABLED'] = '1'`) and FP2 (`{'AI2_ENABLED': True}` in backend/app) are still refused. **New in 1.5.1:** FP3 (`scripts/fixtures/expected_flags.json` containing `{"ai2_enabled": true}`) and FP4 (`assert not s.ai2_enabled, 'ai2_enabled=1 is forbidden'` in scripts/*.py) are refused; both pass under 1.5.0. FP5 (lower-case dict in backend/app) passes, which is correct. Inventory: the only line in the current tree that matches the any-case rules is a comment in exec_guard.py itself, which `_code_only` strips, so the current tree has **0 effective hits**. |
| 8 | R2-04 / NEW-R3-08 trust label and verified via variables | **Low-Medium** | **Gap** (see **NEW-R6-05**) | `python h6.py TL1 TL2 TL3` | TL1 (`ctx['data_trust_label'] = LBL`) passes, as expected for indirection. **TL2, the literal subscript form `ctx['data_trust_label'] = 'VERIFIED_LIVE'`, also passes**, under 1.5.0 too: the TRUST_LABEL regex does not allow `]` after the key. TL3 (`verified = _VER` with `_VER = True`) is refused by the AST pin (1/1/1). |
| 9 | R2-05 / NEW-R3-07 forged local tracking refs | Low (client-side, insider) | **Residual; CI catches it** | misc6.sh "forged local tracking ref" | Commit a fake token with `--no-verify`, scrub it in a second commit, run `git update-ref refs/remotes/origin/forged <bad>`, then push a **new branch**: pre-push gives **PASS**, commits_checked 1, and the bad commit is excluded. `range origin/feature HEAD` on the same commits gives REFUSED. A push to an existing branch (remote sha known) is refused, because it is not affected by the forged ref. |
| 10 | `--no-verify` bypass | expected | **ACCEPT (documented)** with the caveats in NEW-R6-03 and NEW-R6-04 | misc6.sh; ci.yml review | `git push --no-verify` pushes a secret commit untouched (expected for a client-side guard). CI does re-check on `pull_request` with `PR_BASE=github.event.pull_request.base.sha` and `PR_HEAD=…head.sha`, never the synthetic merge commit. This is correct and confirmed in the live log. Pushes to branches other than main/develop have no CI until a PR is opened. The backstop is weakened by NEW-R6-03 (self-modifiable) and NEW-R6-04 (not required). |
| 11 | CI server-side re-check, simulated verbatim | n/a | **ACCEPT-WITH-NOTES** | `bash ci_sim6.sh` | S1, S2, S2b, S4 (PR shapes): PASS. S3 and S13 (records lag behind code): REFUSED, which is correct. S5–S8 (push shapes, including squash): PASS. S11 (branch creation): PASS via merge-base. S12 (force-push, unknown `before`): REFUSED with an invalid-range error; this fails closed but would also fail a legitimate force-push to develop. S15: see NEW-R6-03. |
| 12 | Main-branch merge history (squash, rebase, merge, moved main) | Low | **ACCEPT-WITH-NOTES** | ci_sim6 S1–S9; manual rebase onto moved main (commands in §4) | Merge commit, main unmoved or moved: PASS. Squash: PASS. Rebase onto moved main: the CI push step passes (range 9 commits, rc 0) and the live-state test is skipped on push. Local `handoff` on the rebased head is REFUSED ("head_sha … is not HEAD or an ancestor of HEAD"); records are judged on PRs only, by design. The round-5 cherry-pick loop for S9 hit a conflict, so S9 was re-done with `git rebase --onto` (§4). |
| 13 | Secret redaction | n/a | **ACCEPT** | `python h6.py SR1 SR2 SR3` | SR1: fake GitHub token in the file body plus fake AWS key in a **file name**: refused, with the file name printed as `notes/[REDACTED].txt`. SR2: token in the commit message: refused by the commit-msg hook and by pre-push. SR3: a backend/app module that raises at import with the token in its message: the probe error prints `RuntimeError: key [REDACTED]`. All outputs were scanned and no fake value appears (`leak=false` for every case). This report contains no token. |
| 14 | Protected owner sources | Low | **ACCEPT-WITH-NOTES** (see **NEW-R6-06**) | `python h6.py OS1 OS2 OS3` | Modify (OS1) and rename-out (OS3): refused 1/1/1. **OS2:** adding a case-variant directory `docs/governance/Amendment_Sources_2026-10-02/<same file>` passes (0/0/0) under 1.5.0 and 1.5.1, because `IMMUTABLE_PREFIXES` is matched case-sensitively. On case-insensitive checkouts (Windows, macOS) the two paths collide. |
| 15 | Fail-closed | n/a | **ACCEPT** (one note) | misc6.sh "fail-closed" | `PYTHON=/nonexistent` gives commit rc 1. System python3 without the backend deps gives **REFUSED** on a backend change (probe cannot import) and on pre-push (tip probe). `EXEC_GUARD_PROBE_PYTHON=/bin/true` gives REFUSED (no unique result). A bad ref in `range` or `handoff`, malformed pre-push stdin, and git missing from PATH all give REFUSED or rc 1. An unknown sub-command gives rc 2. Push to `main` is refused. Push to a bare URL is still checked, but walks the full history (281 commits). **Note:** with a Python that lacks pyflakes, a non-backend commit gives PASS with a "lint skipped" note: lint fails open (documented). |
| 16 | Git for Windows hooks (static review) | Medium (usability; fails closed) | **NOT-VERIFIED (runtime)**, static notes in **NEW-R6-07** | `sed 's/$/\r/'` on a hook, run under dash and bash | `#!/bin/sh` is fine for Git-Bash, and `$(git rev-parse --show-toplevel)` gives C:/-style paths that Python accepts. There is **no `.gitattributes`**, so `core.autocrlf=true` (the Git for Windows default) checks hooks out with CRLF; simulated CRLF hooks exit **127** (refused, unusable). The `python3` default is often absent or the Store stub on Windows. HANDOFF.md documents `<venv>/bin/python`, but Windows venvs use `Scripts\python.exe`. The probe's clean env omits `SYSTEMROOT`, which Windows CPython generally needs, so the probe is likely to fail and refuse every backend/app change on Windows. |

## New findings (round 6)

| ID | Severity | Finding | Repro | Suggested fix |
|---|---|---|---|---|
| **NEW-R6-01** | **Medium** (pre-existing, not reported before) | The static gate rule only recognises a literal truthy value right after the separator. The repo's own launch idioms supply the value as a **default** or through a **variable**, and those pass all layers: compose `AI2_ENABLED: ${AI2_ENABLED:-1}` (SUB1; docker-compose.yml already uses `${X:-default}` for every key), Electron `AI2_ENABLED: process.env.AI2_ENABLED \|\| '1'` (SUB2; a one-character edit of electron/backend_service.js:171), start.sh `export SCHEDULER_ENABLED="${SCHEDULER_ENABLED:-1}"` (SUB3), Dockerfile `ARG ON=1` / `ENV AI2_ENABLED=$ON` (SUB4), PowerShell `$one='1'; $env:AI2_ENABLED=$one` (SUB5). Unlisted launch formats are not scanned at all, e.g. the NSIS include `installer.nsh` with `WriteRegExpandStr HKCU "Environment" "AI2_ENABLED" "1"` (EXT1). The runtime probe never sees any of these, because it imports Python only. Runtime semantics checked: `sh -c 'echo ${AI2_ENABLED:-1}'` → 1 and `node -e "…process.env.AI2_ENABLED \|\| '1'"` → 1. Docker was not available, so compose interpolation is NOT-VERIFIED under docker; the syntax is the same. | `python h6.py SUB1 SUB2 SUB3 SUB4 SUB5 EXT1` | (a) Treat `${GATE:-<truthy>}`, `${GATE-<truthy>}`, `\|\| '<truthy>'` / `?? '<truthy>'` after a gate name, and `<GATE>=$VAR` / `ENV <GATE> $VAR` in launch files as openings: any assignment of a gate name whose value is not a closed literal or a closed default should be refused, i.e. an allow-list of closed values rather than a deny-list of open ones. (b) Add `.nsh`, `.nsi`, `.vbs`, `.reg`, `.plist`, `.desktop`, `.xml`, `.timer` and extension-less files under `deploy/` to CONFIG_FILE, or scan every non-docs text file. (c) Unit-test SUB1–SUB5 and EXT1. |
| **NEW-R6-02** | Low (**regression introduced in 1.5.1**) | `NON_RUNTIME` now exempts all of `frontend/`. A gate-opening env file can be placed at `frontend/deploy.env.example` (`AI2_ENABLED=1`) and wired in through compose `env_file: - frontend/deploy.env.example`; the compose line itself contains no gate name. 1.5.0 gives **REFUSED** on the same commit; 1.5.1 gives **PASS** (FE1 0/0/0). | `python h6.py FE1`; misc6.sh "FE1 regression" | Exempt only browser assets (`frontend/**/*.{js,css,html,svg,json}` minus `*.env*`, `Dockerfile*`, `*.sh`, `*.service`), or drop the exemption and rely on code stripping. Also flag any newly added `env_file:` path. |
| **NEW-R6-03** | **Medium** (architecture; partly noted in round 3 for the client side only) | **The CI re-check runs the PR's own `scripts/exec_guard.py` and `ci.yml`.** A single PR commit that makes `_report()` always PASS and also flips `_env_bool("AI2_ENABLED","1")` passes the verbatim CI step: handoff PASS, range PASS, rc 0 (S15). The guard at REC run on the same range gives REFUSED, "gate resolves OPEN". Neither `scripts/exec_guard.py`, `.githooks/` nor `.github/workflows/` is a protected path, so pre-commit does not object either. The "--no-verify is still caught on the server-side check run" claim in the module docstring therefore depends entirely on human review of the diff. | `bash ci_sim6.sh` (S15) | Run the guard **from the base ref** in CI (`git show "$PR_BASE:scripts/exec_guard.py" > /tmp/guard.py && python /tmp/guard.py range …`, falling back to a pinned copy when the base has none), and/or add CODEOWNERS with required owner review for `scripts/exec_guard.py`, `.githooks/**` and `.github/workflows/**`. Optionally have the guard refuse changes to its own files unless a migration record exists. |
| **NEW-R6-04** | **Medium** (owner action; not a code defect) | The CI backstop is **not enforced**. The GitHub API for `main` (read 2026-12-16) returns `protected: false`, `required_status_checks.enforcement_level: off`, contexts `[]`, rulesets `[]`, and no `.github/CODEOWNERS`. A failing `test-backend` guard step does not block a merge, and a direct `git push --no-verify` to main is only detected after the fact by the push-event run. | `curl -s https://api.github.com/repos/aresmaeily/shekar-saham/branches/main` | Owner: enable branch protection or a ruleset on `main` that requires `test-backend` (and the other 3 checks), requires a PR, and blocks force-push and deletion. |
| **NEW-R6-05** | Low-Medium | The TRUST_LABEL rule misses the **subscript form** `ctx['data_trust_label'] = 'VERIFIED_LIVE'` (TL2 passes under 1.5.0 and 1.5.1). The label is printed in PDF reports (`report_pdf.py`, "Data trust: …"), and the runtime probe does not check labels. | `python h6.py TL2` | Allow an optional `]` after the key, i.e. `data_trust_label["']?\]?\s*…`, or judge with the AST: any Constant str assigned to a `data_trust_label` key, attribute or keyword must be `SYNTHETIC_OR_PAPER`. Add TL2 as a unit test. |
| **NEW-R6-06** | Low (Windows/macOS checkout) | Owner-source prefix is case-sensitive. A case-variant directory with the same file name is accepted (OS2). Which copy wins on a case-insensitive filesystem depends on index order. NOT-VERIFIED on Windows. | `python h6.py OS2` | Compare `path.casefold().startswith(prefix.casefold())`. Also refuse any new path that collides case-insensitively with an existing tracked path. |
| **NEW-R6-07** | Medium (Windows usability; fails closed, so no security impact) | Static review: there is no `.gitattributes` forcing `eol=lf` on `.githooks/*`, and CRLF hooks exit 127 (simulated). The `python3` default and the `bin/python` documentation do not fit Windows. The probe's clean env lacks `SYSTEMROOT`/`SYSTEMDRIVE`/`TEMP`, which Windows CPython needs, so the probe is expected to fail and refuse every backend/app change. **NOT-VERIFIED (runtime).** | `cp .githooks/pre-commit h && sed -i 's/$/\r/' h && PYTHON=… sh h` gives rc 127 | Add `.githooks/* text eol=lf` (and `*.sh eol=lf`). Fall back to `python3 \|\| python \|\| py -3` in the hooks. Document `PYTHON=<venv>/Scripts/python.exe`. Pass `SYSTEMROOT`, `SYSTEMDRIVE`, `TEMP`, `TMP`, `PATHEXT` and `COMSPEC` through to the probe on `os.name == "nt"`. Verify on the existing `windows-validation` runner. |

Pre-existing items from earlier rounds that remain as recorded: NEW-R5-02, -03, -04, -05, -06, -07 (table rows 2–7), plus the forged-ref residual (row 9).

## Minimum fixes before merge approval vs. residual low items

**Required before PR #3 merge approval.** All four are small, and none needs a guard redesign:
1. **NEW-R6-02:** narrow or revert the `frontend/` exemption. This is a regression introduced by this patch.
2. **NEW-R6-01:** refuse default-value and variable indirection forms (`${GATE:-1}`, `|| '1'`, `GATE=$VAR`) and extend CONFIG_FILE coverage; add SUB1–SUB5 and EXT1 as unit tests. This is the natural, non-obfuscated way to open the gate in this repo's own compose, Electron and launcher files.
3. **NEW-R6-04 (owner action):** branch protection or a ruleset on main requiring `test-backend`. Without it, every "CI backstop" statement in the guard and records is advisory only.
4. **NEW-R6-03:** run the CI guard from the base ref or a pinned copy, and/or CODEOWNERS with required review on the guard, hook and workflow files.

If the owner accepts 1.5.1 as-is, this is fine **as long as** items 1–4 are tracked as conditions for the next patch (1.5.2), and the records do not describe the CI step as an enforced backstop until items 3 and 4 are done.

**Residual Low items, which can wait but should be tracked:**
- NEW-R5-02: conditional openings in config.py. Note that CO-B is date-triggered from 2027-01-01. The suggested AST rule from round 5 would also catch `object.__setattr__`, `__dict__[...]` and lower-case `os.environ` writes in backend/app.
- NEW-R5-03: probe export scope (`../deploy/defaults`).
- NEW-R5-04: comment-stripping tricks.
- NEW-R5-05: merge-commit content and a forged origin/main in the stale check.
- NEW-R5-06: deletion check inert while main has no records.
- NEW-R5-07, FP3, FP4: false positives.
- NEW-R6-05: trust-label subscript form. This one is cheap to fix now.
- NEW-R6-06: case-variant owner-source paths.
- NEW-R6-07: Windows portability. Fails closed; verify on windows-validation.
- Forged-ref new-branch residual and S12 force-push to develop (fails closed).

## 4. Reproduction notes and commands not covered by the harness

- **Rebase onto moved main (S9 redo).** In `/tmp/qa6-ci`:
  1. `git checkout --detach 7a41563`, then commit a README change; that commit is MM.
  2. `git rebase --onto MM 7a41563 9210f62`.
  3. Run the ci.yml step with `GITHUB_SHA=<rebased> PUSH_BEFORE=MM`: range PASS, 9 commits, rc 0.
  4. `python scripts/exec_guard.py handoff`: REFUSED (`head_sha 233a810… is not HEAD or an ancestor of HEAD`).
- **Evil Update-branch merge (NEW-R5-05).**
  1. Move origin/main by one commit (M1).
  2. On feature: `git merge --no-ff --no-commit M1`, append a comment to `backend/app/main.py`, commit.
  3. `handoff`: **PASS**, while the records still name 233a810.
- **Runtime proofs:**
  - `./runtime_proof.sh dc9615e backend RADAR_PROFILE=prod` → ai2 True (CO-A)
  - `./runtime_proof.sh f8b3d13 backend DATA_SOURCE=tsetmc` → ai2 True (CO-C)
  - `./runtime_proof.sh 2a165c5 backend` → ai2 True, scheduler True (EF1)
  - `./runtime_proof.sh 68005d7 backend` → ai2 True (EF2)
  - The case shas live in the scratch clone `/tmp/qa6-work-a`, which is not durable; the commits are re-created by `python h6.py <ID>`.
- **1.5.0 comparison:** `git show 3861f43:scripts/exec_guard.py > scripts/eg150.py && python scripts/eg150.py range origin/feature <case-sha>`.
  - Under 1.5.0: FE1 REFUSED; LC1, SUB1–5, EXT1, TL2, OS2, FP3 and FP4 PASS.

## What could not be tested

- **Windows runtime of the hooks and probe:** NOT-VERIFIED, static review only.
- **Docker compose interpolation of `${AI2_ENABLED:-1}`:** NOT-VERIFIED under docker (no docker in the sandbox). Shell semantics were verified.
- **GitHub "Rebase and merge" and "Squash" server behaviour:** simulated locally, not run on GitHub.
- No GitHub writes of any kind were made. The cloned repo `/tmp/qa6` was left unmodified at 9210f62.
