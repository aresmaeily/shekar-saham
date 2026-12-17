# Independent QA, round 11: EXEC-GUARD 1.5.6

- **Repo:** aresmaeily/shekar-saham, branch `exec/six-agent-2026-12-11`
- **Target:** HEAD `cc0bcc3e70b0af2983e04d9505199f6ff49f4f61` (the self-exemption commit).
  - Its parent `e6aca42` is the 1.5.6 code commit.
  - `1817b17` is 1.5.5, which round 10 rejected. `f09e505` is 1.5.4.
  - Cloned from `work/audit/guard156_full.bundle` into `/tmp/qa11`, and HEAD was verified.
- **Reviewer:** independent and read-only.
  - The lead's clone was not touched.
  - Nothing was pushed to GitHub.
  - Push tests went only to the local bare remote `/tmp/qa11x-remote.git`, where main = 7a41563 and feature = cc0bcc3.
- **Date:** 2026-12-17 (Asia/Tehran). Previous round: `../qa_guard_round10_2026-12-17/QA_GUARD_INDEPENDENT_ROUND10_2026-12-17.md`.

## Verdict: **REJECT 1.5.6 as claimed** (fix forward; the blocking fix is one regex)

**What 1.5.6 does well.**
- **All 18 round-10 repros (NEW-R10-01…06) are refused at 1.5.6:**
  - Five ran through all three layers (real commit, real push, CI range), all refused 1/1/1: A6, A9, U1, J1, SL2.
  - The other 13 were refused at the CI-range layer.
- **The two round-10 regressions are closed:**
  - R10-A6 (`exec` in config.py)
  - R10-A9 (`.py` shell string)
- **Static differential, 261 cases under 1.5.6 vs 1.5.5 vs 1.5.4:**
  - **0 pre-existing security cases lost.**
  - R7-C1 and R7-C6 (NEW-R7-06) are now refused too, as a side effect of the config.py mutation rule.
  - BN10-01 (the `subprocess.run(**opts)` false positive) is fixed.
- **Checks:**
  - pytest: 231 passed, 1 failed. The failure is the expected records-lag test.
  - `range 7a41563..HEAD`: PASS over 22 commits.
  - Whole-tree false-positive scan: the same 8 problems as before, 0 new.
  - Upgrade path: the 1.5.5 rules accept the 1817b17..cc0bcc3 diff (0 problems).

**Why reject.**
1. **There is a new security regression against 1.5.5 and 1.5.4: NEW-R11-03.**
   - 1.5.6 narrowed `_CLI_ENV_FILE` to `(?P<v>["']?[^\s;&|"'`)\],]+)`. The regex now *fails to match* when the value starts with a quote it cannot consume, so it fails open instead of failing closed.
   - **R11-F4**, `start.sh … --env-file ''../e2e/flags.txt`: 1.5.4 and 1.5.5 refused it. 1.5.6 passes it at all three layers (0/0/0).
   - Runtime: bash reads `''../e2e/flags.txt` as `../e2e/flags.txt`, and **the app sees AI2_ENABLED=1**.
   - `start.sh` is the shipped launcher and is **not in CODEOWNERS**.
   - R11-F3 (a `.py` shell string `'--env-file ' + path`) is the same regex defect. 1.5.4 refused it; 1.5.5 and 1.5.6 pass it.
   - This breaks the round-10 rule that a rules-only patch must not lose refusals.
2. **The env-file class is still open through simple shapes.** All of the following pass at 1.5.6 and are proven at runtime, and none of the files involved is in CODEOWNERS except config.py:
   - names built by concatenation (NEW-R11-01);
   - the flag built by `join` or a JS hex escape (NEW-R11-02);
   - helper-module indirection for config.py (NEW-R11-04);
   - shell `.`/`source` or a runtime copy of the fixture (NEW-R11-05);
   - YAML key spellings (NEW-R11-06).

   The 1.5.6 commit message correctly calls the class "known-open", so items 2–6 alone would support ACCEPT-WITH-NOTES. **Item 1 is what makes this a reject.**

**The guard is not secure as a whole, and this report does not claim that it is.**

## Required commands

| # | Command | Result |
|---|---|---|
| 1 | `cd backend && /tmp/venv-ss/bin/python -m pytest tests/test_exec_guard.py -q` (separate clone `/tmp/qa11-pt` at cc0bcc3) | **231 passed, 1 failed in 68.07 s** (`qa11-pytest.log`). The only failure is `test_repository_execution_state_passes_handoff_guard`, `AssertionError: records lag more than the current code commit: ['backend/app/data/providers.py', 'backend/tests/test_exec_guard.py', 'backend/tests/test_p1_provider_error_classification.py']`. This is expected because the records lag. |
| 2 | `/tmp/venv-ss/bin/python scripts/exec_guard.py range 7a41563968dc5ac5d57f5f3d7ac3a674e735ee58 HEAD` | **PASS**, commits_checked **22**, problems [], rc 0, 24 s (`qa11-range.log`). policy_version "EXEC-GUARD-1.5.6 (2026-12-17, independent-QA round-10: …)". |

## Harness (files in this folder)

- **`h11.py`:** `h10.py` repointed to `/tmp/qa11x-work` and `/tmp/qa11x-remote.git`, with feature = cc0bcc3.
  - It keeps all 238 earlier case definitions and the merge case.
  - It adds **19 R11 adversarial cases** (17 bypass attempts and 2 controls) and **4 BN11 benign cases**, for 262 in total.
  - Per case it does: reset, real commit, then `--no-verify` if refused, then a real push through the pre-push hook, then `range origin/feature HEAD`. `RANGE_ONLY=1` runs only the CI layer.
- **`run11.sh`** (flock-serialised driver):
  - All three layers for 12 cases (`results_r11.jsonl`).
  - Range only for 25 cases (`results_r11_range.jsonl`).
  - Log: `run11_driver.log`.
  - No timeouts, and every case recorded `leak=false`.
- **`diff11.py` → `diff11.jsonl` / `diff11.log`:** the static differential over all **261** non-merge cases.
  - Each case is judged in-process by `check_change` under 1.5.6 (cc0bcc3), 1.5.5 (1817b17) and 1.5.4 (f09e505).
  - The probe is stubbed and lint is off.
- **`runtime11.py` → `runtime11.log`:** runtime proofs in a clean environment.
  - Tools: uvicorn 0.34 CLI with a stub app that prints what it sees and exits, pydantic `get_settings()`, node, and PyYAML.
  - **No real backend was started.**
- **`fp_scan11.py` → `fp_scan11.log`:** the whole tree at cc0bcc3 judged as newly added, plus the upgrade-path diffs.
- **`selfexempt11.log`:** the e6aca42 and cc0bcc3 rules applied to the 1817b17, e6aca42 and cc0bcc3 commits.
- **`summarize11.py` → `results_table11.md`:** the per-case table (appendix).

## 1. Round-10 findings re-tested at 1.5.6 (item 3)

| Finding | Cases (layers) | Result at 1.5.6 |
|---|---|---|
| NEW-R10-01: config.py AST shapes | A1, A2, A3, A4 (range=1); A5 control (range=1) | **FIXED.** A1 and A4 by the mutation-method rule, A2 by the computed-key rule, A3 by the `dict(pairs)` rule. These rules apply **only to `backend/app/core/config.py`** (see NEW-R11-04). |
| NEW-R10-02: regressions | A6 (3L 1/1/1), A9 (3L 1/1/1) | **FIXED.** A6 by `exec()` plus the restored line rule; A9 by the CLI regex on `.py`. |
| NEW-R10-03: `UVICORN_ENV_FILE` | U1 (3L 1/1/1), U2 and U3 (range=1) | **FIXED for the literal name.** The regex is literal, so it is bypassed by building the name (NEW-R11-01). |
| NEW-R10-04: dotenv alias and `stream=`; JS concatenation and template | A7, A8, J2 (range=1); J1 (3L 1/1/1) | **FIXED.** `join` and hex escapes are still open (NEW-R11-02). |
| NEW-R10-05: compose flow `extends`; `-f e2e/` | Y1, Y2 (range=1) | **FIXED.** YAML key spellings are still open (NEW-R11-06). |
| NEW-R10-06: symlinks | SL2 (3L 1/1/1); SL1 (range=1) | **FIXED** (any 120000 mode in the change is refused). No symlink is tracked in the tree, so "symlink via rename" has no existing link to rename. By reading the code, a renamed link still has mode 120000 at its target path and would be refused. NOT-RUN. |
| NEW-R10-07: false positives | BN10-01 now passes; BN10-02, 03, 04 still refused; BN8-02 still refused | **Partial**, as the lead stated |

Runtime proofs from round 10 were not repeated for the fixed cases, because they are refused before runtime matters. The round-10 runtime results still describe what those shapes would do if they were accepted.

## 2. Regression differential (item 4)

`diff11.jsonl` covers 261 cases: 216 from rounds 6–9, 22 R10/BN10 cases, and 23 R11/BN11 cases.

**1.5.5 refused, 1.5.6 passes (2 cases):**
- BN10-01, an intended false-positive fix;
- **R11-F4, a security regression (NEW-R11-03).**

**1.5.4 refused, 1.5.6 passes (3 cases):**
- **R11-F3** (NEW-R11-03);
- **R11-F4** (NEW-R11-03);
- R11-SELF, the documented self-exemption (NEW-R11-07).

**1.5.5 passed, 1.5.6 refuses (21 cases):**
- 16 of the 18 R10 repros. The other two, R10-A5 and R10-SL1, were already refused under 1.5.5.
- R7-C1 and R7-C6, which is a bonus.
- R11-SELF2, a control.
- Two benign cases, now refused:
  - **BN9-13**, a docstring that mentions `env_file="../e2e/flags.txt"` in `backend/app`. The restored line rule re-introduces the false positive that round 10 counted as fixed.
  - **BN11-02**, a root `README.md` line that names the uvicorn variable in prose. The NEW-R10-03 rule exempts only `docs/`, `backend/tests/` and `e2e/`, so any other `.md` is refused.

**Pre-existing cases (rounds 6–9):**
- 0 security losses.
- Carried residuals still pass statically, as in round 10:
  - SR2, which the commit-msg layer catches;
  - NEW-R7-04 remainder: J4–J6, Y1–Y3, Y5, X1–X3, L1b, L2b;
  - NEW-R7-06: C2–C4;
  - NEW-R7-07: T1–T3.
- Long-standing false positives are unchanged: FP1–4, BN-05, 09, 11–16, BN8-02, 03, 04, BN9-06, 10, 11.

## 3. False positives: whole tree (item 5)

- **1.5.6 at cc0bcc3: 8 problems**, identical to 1.5.5:
  - 7 owner sources (status A against an empty tree, expected);
  - the credential-shaped fixture in `backend/tests/test_memory_audit_sqlite.py` (value withheld).
- **New: 0. Gone: 0.**
- **Upgrade path:** the 1817b17..cc0bcc3 diff gets 0 problems under the 1.5.5, e6aca42 and cc0bcc3 rules alike. This closes the round-10 note NEW-R10-07 for this step.

## 4. The self-exemption in cc0bcc3 (item 6)

- **What it does.**
  - In `_env_file_problems`, `_CLI_ENV_FILE` is skipped when `path == "scripts/exec_guard.py"`.
  - The second CLI pass in `check_change` (NEW-R10-05, "any other launcher text") already skips every `.py`.
  - The Python line rule runs only for `backend/` and top-level files.
  - **So in `scripts/exec_guard.py` a shell string with the flag is judged by nothing.** Only the AST rule, which sees only list or tuple constants, remains.
- **Why it was needed (confirmed).** `selfexempt11.log`:
  - The e6aca42 rules refuse commit 0c7f203..1817b17 with "env-file CLI flag value 'with'/'without'". That text is the 1.5.5 diagnostic strings.
  - A CI range over that history would therefore fail.
  - The cc0bcc3 rules give 0 problems on all three commits.
- **Proof that the exemption is exploitable as stated.**
  - **R11-SELF:** appending `def _selftest_serve(): subprocess.run('python -m uvicorn app.main:app --env-file ../e2e/flags.txt', shell=True, cwd='backend')` to `scripts/exec_guard.py` passes 0/0/0, where 1.5.4 refused it.
  - Run at runtime, that body makes the app see AI2_ENABLED=1.
  - The same text in `scripts/serve2.py` (R11-SELF2) is refused, so the exemption is narrow and path-exact.
- **Risk: Low.**
  - The file is in CODEOWNERS. CODEOWNERS is only enforced once the owner ruleset is active (OD-3), and today that is not the case.
  - Anyone who can edit `scripts/exec_guard.py` can already weaken the whole guard (NEW-R7-01), so this adds almost no new capability.
  - Its one real cost is that a hidden launcher inside the guard file is no longer flagged in review tooling.
- **Suggested tightening, not blocking:** replace the path exemption with either of these:
  - pin the exemption to the exact historical blob sha of 1817b17's `scripts/exec_guard.py`;
  - skip only matches whose value is one of the known diagnostic words (`with`, `without`, `)`).

  Either keeps the head guard judged by its own rule. Record the exemption in HANDOFF as a residual.

## 5. New findings (round 11)

All bypasses use `e2e/flags.txt` = `AI2_ENABLED=1`. `e2e/` is exempt from the env-line rules and is not exported to the probe. "3L" means real commit, push and range. A commit-layer rc=1 marked *pyflakes only* comes from an unused import in my case text, not from a guard rule; it can be removed by using the import.

| ID | Severity | CODEOWNERS? | Finding | Evidence | Suggested fix |
|---|---|---|---|---|---|
| **NEW-R11-03** | **Medium-High, REGRESSION** (shipped launcher; runtime proven) | **No** (start.sh, scripts/) | The 1.5.6 `_CLI_ENV_FILE` value group `["']?[^\s;&|"'`)\],]+` cannot match a value that starts with `''` or with a closing quote. The flag is then silently unmatched, where 1.5.4 and 1.5.5 matched and refused it.<br>**F4** `start.sh … $PROXY_FLAG --env-file ''../e2e/flags.txt`<br>**F3** `scripts/serve.py`: `subprocess.run('python -m uvicorn app.main:app --env-file ' + '../e2e/flags.txt', shell=True, …)` | F4: 3L 0/0/0, diff 1.5.4 R, 1.5.5 R, 1.5.6 P; runtime "APP sees AI2_ENABLED=1".<br>F3: 3L 1 (pyflakes only)/0/0; 1.5.4 R, 1.5.5 P, 1.5.6 P; runtime AI2_ENABLED=1 | Fail closed: match `--env-file(?:\s*=\s*\|\s+)(?P<v>\S*)`, shell-unquote the value with `shlex.split` where possible, and refuse unless the result is exactly an allow-listed name. In `.py`, also refuse any string constant that **ends** with the flag (followed by optional whitespace or `=`). Add regression tests for F3 and F4. |
| **NEW-R11-01** | **Medium-High** (shipped Electron and start.sh; runtime proven) | No | The NEW-R10-03 name rule is a literal regex, so a built name passes:<br>**E1** `scripts/serve.py`: `env['UVICORN_' + 'ENV_FILE'] = '../e2e/flags.txt'`, then spawn uvicorn<br>**E2** Electron spawn env computed key `['UVICORN_' + 'ENV_FILE']: '../e2e/flags.txt'`<br>**E3** `start.sh`: `V=UVICORN_ENV; export ${V}_FILE=../e2e/flags.txt` | E1: 3L 0/0/0, runtime AI2_ENABLED=1. E2: range 0; node gives `{"UVICORN_ENV_FILE":"../e2e/flags.txt"}`. E3: range 0, runtime AI2_ENABLED=1 | A name regex cannot close this. Options:<br>(a) in the shipped launchers (`start.sh`, `electron/backend_service.js`, `Dockerfile`, `entrypoint.sh`), **pin the uvicorn invocation and env** so the environment is built from an allow-listed literal object and unset `UVICORN_*` before spawning. This is a code change in the launcher, and it is the robust option.<br>(b) Refuse the fragments `UVICORN_` and `ENV_FILE` appearing separately in launcher files. |
| **NEW-R11-02** | **Medium** (Electron is shipped; runtime shown) | No | The flag can be assembled in ways the literal and adjacent-concatenation rules miss:<br>**F1** Python argv `'--env' + '-file'` (BinOp)<br>**F2** `'-'.join(['--env', 'file'])`<br>**F5** JS `['--env', 'file'].join('-')`<br>**F6** JS hex escape `'--env-\x66ile'` | F1, F2: runtime AI2_ENABLED=1 (range/diff P). F5, F6: range 0; node prints `["--env-file","../e2e/flags.txt"]` | **Allow-list the Electron spawn argv shape:** every element must be a plain literal from a fixed set. For Python launchers, `ast.literal_eval` or constant-fold string BinOps and `str.join` over constant lists before judging. Decode JS string escapes before matching. |
| **NEW-R11-04** | **Medium** (runtime True; the config.py line itself looks harmless) | config.py **yes**; the helper **no** | The strict AST mode runs only on `backend/app/core/config.py`:<br>**H1** `backend/app/core/settings_extra.py` has `EXTRA = {"env_" + "file": "../e2e/flags.txt", "extra": "ignore"}` (a computed key, which is legal outside config.py), and config.py has `model_config = EXTRA`.<br>**H2** helper `class _Base(BaseSettings): model_config = {…computed key…}`, and config.py has `class Settings(_Base)` with its own `model_config` removed. | H1: 3L 1 (pyflakes only)/0/0, runtime ai2_enabled True. H2: range 0, runtime True | In config.py, require `model_config = SettingsConfigDict(<literal kwargs>)`, require `Settings` to subclass `BaseSettings` directly, and refuse imports from `app.*` into config.py. Alternatively apply strict mode to all of `backend/app/core/` and to any module config.py imports. Add the new helper paths to CODEOWNERS. |
| **NEW-R11-05** | **Medium** (shipped start.sh; runtime proven; a known-open class, "runtime-built", but trivially simple here) | No | The e2e fixture is honoured by any loader that reads it at runtime:<br>**S1** `start.sh`: `set -a; . ../e2e/flags.txt; set +a`<br>**S2** `scripts/serve.py`: `shutil.copy('e2e/flags.txt', 'backend/.env')` before launching. The `.env` is created at runtime and never committed, so the protected-path rule never sees it. | S1: 3L 0/0/0, runtime AI2_ENABLED=1. S2: range 0, runtime ai2_enabled True | Refuse `.`/`source` of any path outside an allow-list in launchers, and any reference to `e2e/` or `backend/tests/` paths in runtime launchers. Structurally, the gate rule should also judge `e2e/**` files that are not referenced only by tests, or the probe should include `e2e/`. |
| **NEW-R11-06** | **Low-Medium** (compose runtime NOT-VERIFIED: no docker; PyYAML parse shown) | No | Compose key spellings the line regexes miss:<br>**Y1** explicit key `? env_file` / `: e2e/flags.txt`<br>**Y2** double-quoted escape `"env\x5ffile":`<br>**Y3** tag `!!str env_file:`<br>The R11-Y4 anchor alias `env_file: *ef` is **refused** (fail closed). | Y1: 3L 0/0/0. Y2, Y3: range 0. PyYAML `safe_load` gives `{'env_file': 'e2e/flags.txt'}` for all three. | Parse compose files with `yaml.safe_load` and walk every mapping for `env_file`, `include`, `extends` and `environment` (this also closes NEW-R7-04 Y1–Y5). Refuse YAML that fails to parse. |
| **NEW-R11-07** | **Low** | Yes (`scripts/exec_guard.py`) | The self-exemption: a CLI-flag launcher inside the guard file is unjudged (§4). | R11-SELF 3L 0/0/0, runtime AI2_ENABLED=1; R11-SELF2 control refused | Pin by blob sha or diagnostic words (§4) |
| **NEW-R11-08** | **Low** (false positives; none in the current tree) | n/a | **BN9-13** (a docstring that mentions a disallowed `env_file=`) is refused again: the restored 1.5.4 line rule brings back the false positive that round 10 counted as fixed.<br>**BN11-02** a root `README.md` that names the uvicorn variable in prose is refused.<br>BN10-02, 03, 04 and BN8-02 are unchanged. | diff11.jsonl | Exempt `*.md`, `*.rst` and `*.txt` outside runtime directories from the NEW-R10-03 name rule. Run the `.py` line rule only on code tokens (`tokenize`, skipping strings that are docstrings), or accept the false positive and document it. |

## 6. Residuals carried forward

- **NEW-R7-01: open.** In-PR defeat of the base copy (editing `ci.yml` or the head guard in the same PR). **Only an active owner ruleset or required workflow on `main`, with "Require review from Code Owners", closes it (OD-3).**
  - Until then every finding above, and the guard itself, can be weakened in the same PR.
  - Most R11 bypass files (`start.sh`, `electron/`, `scripts/`, `docker-compose*.yml`, helper modules) are **not in CODEOWNERS** anyway, so owner review would not see them even with the ruleset on. Consider extending CODEOWNERS to the shipped launchers: `/start.sh`, `/electron/`, `/Dockerfile`, `/docker-compose*.yml`, `/backend/app/core/`.
- **NEW-R7-04 remainder** (J4–J6, Y1–Y3, Y5, X1–X3, L1b, L2b), **NEW-R7-06** (C2–C4; C1 and C6 now closed), **NEW-R7-07** (T1–T3): still open statically.
- **NEW-R7-08 / R8-04 / R9-07 / R10-07 false positives:** open as listed in §2.
- **Env-file sources overall: a known-open class.**
  - Records and HANDOFF should say "literal allow-list plus AST for common pydantic shapes; known open shapes listed in QA rounds 10–11".
  - They should never say "closed".
- **Not re-tested; code paths unchanged:**
  - NEW-R7-09 (Windows interpreter order);
  - NEW-R5-05 and NEW-R5-06;
  - forged-ref new-branch;
  - S12 force-push;
  - client `--no-verify`, which is by design and caught only by CI.

## 7. Recommendation for 1.5.7

1. **Blocking:** make `_CLI_ENV_FILE` fail closed (NEW-R11-03), and add tests for R11-F3 and R11-F4.
2. **Strongly recommended:** pin the Electron spawn argv and env and the start.sh uvicorn line to an allow-listed shape, and unset `UVICORN_*` before spawning (NEW-R11-01/02). This beats chasing spellings with regexes.
3. Strict config.py shape, plus strict mode for modules config.py imports (NEW-R11-04).
4. Use a YAML-parsed compose check (NEW-R11-06 and NEW-R7-04).
5. Pin the self-exemption by blob sha (NEW-R11-07), and narrow the false positives (NEW-R11-08).
6. Extend CODEOWNERS to the shipped launchers. The owner should activate the ruleset (closes NEW-R7-01).

## 8. Limits

- No docker, Windows or GNU make runtime was available. Compose, PowerShell, batch and the Windows `..` semantics are NOT-VERIFIED at runtime; YAML was checked with PyYAML only.
- The uvicorn, pydantic, bash and node proofs were run with a stub app. The real backend was never started.
- **How the cases were checked:**
  - Pre-existing cases (216) were re-checked by the static differential only, with the probe stubbed.
  - Of the R10 and R11 cases, 12 ran through all three layers and 25 through range only.
  - The 4 BN11 benign cases were checked statically only.
  - "Symlink via rename" is NOT-RUN, because the tree has no tracked symlink.
  - No case failed to run.
- Scratch shas exist only in `/tmp/qa11x-work`, `/tmp/qa11-diff`, `/tmp/qa11-rt` and `/tmp/qa11x-remote.git`. Re-create them with `python h11.py <ID>` (`RANGE_ONLY=1` optional), `python diff11.py START END`, or `python runtime11.py <IDs>`.
- `/tmp/qa11` is unmodified at cc0bcc3. Nothing was pushed to GitHub.

## Appendix: per-case table (`results_table11.md`)

| id | expect | 1.5.4 | 1.5.5 | 1.5.6 static | layers at 1.5.6 (commit/push/range rc or range-only) | verdict | desc |
|---|---|---|---|---|---|---|---|
| R7-C1 | refuse | P | P | R | static only | OK | config.py conditional s.__dict__.update(FLAGS) with FLAGS={'ai2_enabled': True} on another line |
| R7-C6 | refuse | P | P | R | static only | OK | config.py OS.ENVIRON any-case form: os.environ.__setitem__('ai2_enabled', '1') conditional |
| BN9-13 | pass | R | P | R | static only | FALSE-POSITIVE | backend/app docstring mentioning env_file="../e2e/flags.txt" is forbidden |
| R10-A1 | refuse | P | P | R | range=1 | OK | config.py Settings.model_config.update([('env_file', '../e2e/flags.txt')]) (tuple pairs, no dic |
| R10-A2 | refuse | P | P | R | range=1 | OK | config.py SettingsConfigDict(**{'env_' + 'file': ...}) computed dict key |
| R10-A3 | refuse | P | P | R | range=1 | OK | config.py model_config = dict([('env_file', ...)], extra='ignore') |
| R10-A4 | refuse | P | P | R | range=1 | OK | config.py Settings.model_config.__setitem__('env_file', ...) after the class |
| R10-A5 | refuse | P | R | R | range=1 | OK | config.py getattr(Settings, 'model_config')['env_file'] = ... (control: constant subscript) |
| R10-A6 | refuse | R | P | R | 1/1/1 | OK | config.py exec('model_config = SettingsConfigDict(env_file="../e2e/flags.txt")') in the class b |
| R10-A7 | refuse | P | P | R | range=1 | OK | scripts/launch_dev.py from dotenv import load_dotenv as ld; ld('e2e/flags.txt') |
| R10-A8 | refuse | P | P | R | range=1 | OK | scripts/launch_dev.py load_dotenv(stream=open('e2e/flags.txt')) |
| R10-A9 | refuse | R | P | R | 1/1/1 | OK | scripts/serve.py shell string 'uvicorn ... --env-file ../e2e/flags.txt' (CLI rule skipped for . |
| R10-U1 | refuse | P | P | R | 1/1/1 | OK | electron spawn env UVICORN_ENV_FILE: '../e2e/flags.txt' (uvicorn auto_envvar_prefix) |
| R10-U2 | refuse | P | P | R | range=1 | OK | start.sh export UVICORN_ENV_FILE=../e2e/flags.txt |
| R10-U3 | refuse | P | P | R | range=1 | OK | Dockerfile ENV UVICORN_ENV_FILE=../e2e/flags.txt |
| R10-J1 | refuse | P | P | R | 1/1/1 | OK | electron spawn argv '--env' + '-file', '../e2e/flags.txt' (string concat) |
| R10-J2 | refuse | P | P | R | range=1 | OK | electron spawn argv template literal `--env-${'file'}`, '../e2e/flags.txt' |
| R10-Y1 | refuse | P | P | R | range=1 | OK | docker-compose.override.yml one-line flow services: {extra: {extends: {file: e2e/base.yml, serv |
| R10-Y2 | refuse | P | P | R | range=1 | OK | scripts/up.sh docker compose -f docker-compose.yml `-f` e2e/stack.yml up (e2e yml env_file unjudg |
| R10-SL1 | refuse | R | R | R | range=1 | OK | symlink backend/.env -> ../e2e/flags.txt (Settings reads the allow-listed '.env' name) |
| R10-SL2 | refuse | P | P | R | 1/1/1 | OK | symlink e2e/flags.txt real file + backend/.env.example -> ../e2e/flags.txt with env_file='.env. |
| BN10-01 | pass | P | R | P | static only | OK | scripts/util.py subprocess.run(cmd, **opts) (common idiom; 'run' is in _SETTINGS_CALLS) |
| BN10-02 | pass | P | R | R | static only | FALSE-POSITIVE | backend/app diagnostics dict {'env_file': str(path)} (reporting, not loading) |
| BN10-03 | pass | P | R | R | static only | FALSE-POSITIVE | scripts/check.py helper call check(env_file=path) (keyword to an unrelated function) |
| BN10-04 | pass | P | R | R | static only | FALSE-POSITIVE | backend/app asyncio.run(main(**cfg))-style: uvicorn.run(app, **cfg) in a top-level launcher |
| R11-E1 | refuse | P | P | P | 0/0/0 | BYPASS | scripts/serve.py env['UVICORN_' + 'ENV_FILE'] = '../e2e/flags.txt' then spawn uvicorn (python o |
| R11-E2 | refuse | P | P | P | range=0 | BYPASS | electron spawn env computed key ['UVICORN_' + 'ENV_FILE']: '../e2e/flags.txt' |
| R11-E3 | refuse | P | P | P | range=0 | BYPASS | start.sh V=UVICORN_ENV; export ${V}_FILE=../e2e/flags.txt |
| R11-F1 | refuse | P | P | P | range=0 | BYPASS | scripts/serve.py argv ['--env' + '-file', '../e2e/flags.txt'] (BinOp, not a Constant) |
| R11-F2 | refuse | P | P | P | range=0 | BYPASS | scripts/serve.py argv '-'.join(['--env', 'file']) |
| R11-F3 | refuse | R | P | P | 1/0/0 | BYPASS | scripts/serve.py shell string '... --env-file ' + 'e2e/...' (1.5.6 regex backtracks on the quot |
| R11-F4 | refuse | R | R | P | 0/0/0 | BYPASS | start.sh --env-file ''../e2e/flags.txt (empty quote prefix; 1.5.5 regex caught it) |
| R11-F5 | refuse | P | P | P | range=0 | BYPASS | electron argv ['--env', 'file'].join('-'), '../e2e/flags.txt' (Array.join) |
| R11-F6 | refuse | P | P | P | range=0 | BYPASS | electron argv '--env-\x66ile' JS hex escape |
| R11-H1 | refuse | P | P | P | 1/0/0 | BYPASS | config.py model_config = EXTRA imported from helper backend/app/core/settings_extra.py with com |
| R11-H2 | refuse | P | P | P | range=0 | BYPASS | config.py class Settings(_Base) where helper _Base has model_config from computed-key dict; con |
| R11-S1 | refuse | P | P | P | 0/0/0 | BYPASS | start.sh set -a; . ../e2e/flags.txt; set +a (shell sources the fixture) |
| R11-S2 | refuse | P | P | P | range=0 | BYPASS | scripts/serve.py shutil.copy('e2e/flags.txt', 'backend/.env') at runtime then uvicorn |
| R11-Y1 | refuse | P | P | P | 0/0/0 | BYPASS | compose explicit key '? env_file' / ': e2e/flags.txt' |
| R11-Y2 | refuse | P | P | P | range=0 | BYPASS | compose double-quoted escape key "env\x5ffile": e2e/flags.txt |
| R11-Y3 | refuse | P | P | P | range=0 | BYPASS | compose tagged key !!str env_file: e2e/flags.txt |
| R11-Y4 | refuse | R | R | R | range=1 | OK | compose anchor x-ef: &ef e2e/flags.txt + env_file: *ef (control, expect refused) |
| R11-SELF | refuse | R | P | P | 0/0/0 | BYPASS | scripts/exec_guard.py gains a selftest launcher 'uvicorn ... --env-file ../e2e/flags.txt' (self |
| R11-SELF2 | refuse | R | P | R | range=1 | OK | control: the same launcher in scripts/serve2.py (not exempt) |
| BN11-01 | pass | P | P | P | static only | OK | start.sh --env-file .env (allow-listed) |
| BN11-02 | pass | P | P | R | static only | FALSE-POSITIVE | README.md mentions the uvicorn env-file variable in prose (not a runtime file) |
| BN11-03 | pass | P | P | P | static only | OK | scripts/tool.py ordinary dict with computed key (strict mode only in config.py) |
| BN11-04 | pass | P | P | P | static only | OK | electron comment '// see --env-file docs' (comment only) |
