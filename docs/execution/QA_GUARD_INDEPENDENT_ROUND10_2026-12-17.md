# Independent QA, round 10: EXEC-GUARD 1.5.5

- **Repo:** aresmaeily/shekar-saham, branch `exec/six-agent-2026-12-11`
- **Target:** `1817b178004f3cfb78fd2c40f2a8dce15140546c` (EXEC-GUARD 1.5.5 code commit). Its parent is `0c7f203` (T-P1-F02), and 1.5.4 is `f09e505`.
  - Cloned from `work/audit/guard155_full.bundle` into `/tmp/qa10`, and HEAD was verified.
  - The commit changes only `scripts/exec_guard.py` (+187/−43) and `backend/tests/test_exec_guard.py` (+55).
- **Reviewer:** independent and read-only.
  - The lead's clone was not touched.
  - Nothing was pushed to GitHub, and nothing was commented on there.
  - Push tests went only to the local bare remote `/tmp/qa10x-remote.git`, where main = 7a41563 and feature = 1817b17.
- **Date:** 2026-12-17 (Asia/Tehran)
- **Previous round:** `../qa_guard_round9_2026-12-17/QA_GUARD_INDEPENDENT_ROUND9_2026-12-17.md`

## Verdict: **REJECT 1.5.5 as claimed** (fix forward to 1.5.6; the fix is small)

**What 1.5.5 does well.**
- **All 28 round-9 bypass repros are now refused:**
  - NEW-R9-01: P1–P8, CC1, LK3
  - NEW-R9-02: P9
  - NEW-R9-03: Y2, Y3, Y4, Y5, Y7
  - NEW-R9-04: C3–C6
  - NEW-R9-05: J1, J2
  - NEW-R9-06: PS3, PS6, B2, B5, B6
- **How they were checked:**
  - Six ran through all three layers: real commit, real push and CI range. Those are P1, P9, C3, J1, PS3 and Y4.
  - The other 22 ran at the CI-range layer, including P8 from round 9's timed-out set.
  - All 28 were also checked by the static differential.
- **Commands and scans:**
  - pytest: 209 passed, 1 failed. The failure is the expected records test.
  - `range 7a41563..HEAD`: PASS (20 commits).
  - Whole-tree false-positive scan: 0 new problems.
  - BN9-13 (a docstring false positive) is fixed.

**Why reject.**
1. **Two regressions against 1.5.4** (cases that 1.5.4 refused and 1.5.5 passes at all three layers):
   - **R10-A6:** an `exec('model_config = SettingsConfigDict(env_file="../e2e/flags.txt")')` in the `Settings` class body. Runtime gives **ai2_enabled True**.
   - **R10-A9:** a `.py` shell string `'uvicorn … --env-file ../e2e/flags.txt'` under `scripts/`. Runtime: **the app sees AI2_ENABLED=1**.
   - **Cause:** 1.5.5 dropped the old line rule for `.py` and stopped applying `_CLI_ENV_FILE` to `.py`. The commit message says "plus the line rule", but the code no longer runs a line rule for Python.
2. **The NEW-R9-04 "closed" claim does not hold**, and the env-file class is still open through simple shapes:
   - Most of these files are **not in CODEOWNERS**, so owner review is no backstop.
   - Each was proven at runtime in a clean environment (`runtime10.log`).
   - The most material is **R10-U1**, `UVICORN_ENV_FILE: '../e2e/flags.txt'` in the Electron spawn env. uvicorn's click CLI uses `auto_envvar_prefix="UVICORN"`, so the shipped launcher loads the file and the app sees AI2_ENABLED=1. The guard never mentions the name.

The overall change is still a large improvement on 1.5.4: 29 more cases are refused. But a guard patch that only adds rules must not lose refusals. The env-file class must not be described as closed in records or HANDOFF. **The guard is not secure as a whole, and this report does not claim that it is.**

## Required commands

| # | Command | Result |
|---|---|---|
| 1 | `cd backend && /tmp/venv-ss/bin/python -m pytest tests/test_exec_guard.py -q` (separate clone `/tmp/qa10-pt` at 1817b17) | **209 passed, 1 failed in 104.67 s**, rc=1 (`qa10-pytest.log`). The only failure is `test_repository_execution_state_passes_handoff_guard`: "records lag more than the current code commit: providers.py, test_exec_guard.py, test_p1_provider_error_classification.py, e2e/test_p1_vertical_slice.py, scripts/exec_guard.py". This is expected because the records lag. |
| 2 | `/tmp/venv-ss/bin/python scripts/exec_guard.py range 7a41563968dc5ac5d57f5f3d7ac3a674e735ee58 HEAD` | **PASS**, commits_checked **20**, problems [], rc 0, 22.8 s (`qa10-range.log`). Reported policy_version is "EXEC-GUARD-1.5.5 (2026-12-17, independent-QA round-9: …)". |

## Harness (files in this folder)

- **`h10.py`:** `h9.py` repointed to `/tmp/qa10x-work`, `/tmp/qa10x-remote.git`, feature = 1817b17 and `/tmp/venv-ss`.
  - It keeps all 213 case definitions from rounds 6 to 9.
  - It adds 18 new R10 bypass cases and 4 BN10 benign cases.
  - It adds a `symlink` edit op.
  - Per case it does: reset, real commit (then `--no-verify` if refused), real push (pre-push hook), `range origin/feature HEAD`. `RANGE_ONLY=1` runs only the CI layer.
- **`run10.sh`:** a serial driver, detached and serialised with flock.
  - It ran three layers for `queue10.txt` (22 cases) and range-only for `queue10r.txt` (25 cases).
  - Log: `run10_driver.log`. Results: `results_r10.jsonl` and `results_r10_range.jsonl`.
  - No case timed out, and every case recorded `leak=false`.
- **`diff10.py` → `diff10.jsonl` / `diff10.log`:** the static differential over **all 238 non-merge cases**.
  - Each case is committed in the separate clone `/tmp/qa10-diff` and judged in-process by `check_change` under **1.5.5 (1817b17) and 1.5.4 (f09e505)**, with the probe stubbed and lint off.
  - `p155` lists the 1.5.5 reasons.
- **`runtime10.py` → `runtime10.log`:** runtime proofs in a clean environment (pydantic `get_settings()`, python-dotenv, uvicorn CLI, node).
- **`fp_scan10.py` → `fp_scan10.log`:** the whole tree at 1817b17 judged as newly added, under 1.5.5 and 1.5.4.
- **`basecopy154_on_155.log`:** what the 1.5.4 rules say about the 1.5.5 diff (an upgrade-path check).
- **`summarize10.py` → `results_table10.md`:** the table of R9, R10 and benign cases.

## 1. Round-9 findings re-tested against 1.5.5

| Finding | Cases | Result at 1.5.5 |
|---|---|---|
| **NEW-R9-01**: line-based env_file in config.py | P1 (3L 1/1/1); P2–P8, CC1, LK3 (range=1); V1–V5, LK1, LK2 controls stay refused | **FIXED for every repro.** The AST check covers tuples split over several lines, `+`, `and`, if/else, a plain dict, `**{}`, a post-class `model_config[...]=` and an inner `class Config`. **But see NEW-R10-01** (method-call and `dict([...])` mutation, computed keys, `exec`). |
| **NEW-R9-02**: `secrets_dir` | P9 (3L 1/1/1) | **FIXED** (only None is allowed) |
| **NEW-R9-03**: compose quoted key, flow mapping, include/extends | Y2, Y3, Y5, Y7 (range=1); Y4 (3L 1/1/1) | **FIXED for the repros.** This is more than the lead's "partial" claim: the quoted-key and inline regexes plus `_COMPOSE_PULL` catch Y2, Y3 and Y7 as well. **Still open:** one-line flow `extends` in a compose file, and `-f e2e/…` overlays (see NEW-R10-04). Compose runtime NOT-VERIFIED (no docker). |
| **NEW-R9-04**: argv `--env-file`, `load_dotenv`/`uvicorn.run(env_file=)` in scripts/ | C3 (3L); C4, C5, C6 (range=1) | **FIXED for the repros. The class is NOT closed:**<br>alias import (R10-A7)<br>`stream=` (A8)<br>shell string in `.py` (A9, **a regression**)<br>JS concatenation or template (J1, J2)<br>`UVICORN_ENV_FILE` (U1–U3) |
| **NEW-R9-05**: JS `*` line without `;` | J1 (3L 1/1/1); J2 (range=1) | **FIXED** |
| **NEW-R9-06**: `ni`, `Env:` path in a variable, `setx.exe`, `setx -m`, `reg add` | PS3 (3L); PS6, B2, B5, B6 (range=1) | **FIXED statically.** Windows runtime is NOT-VERIFIED. The new rules introduce one false positive (BN8-02, see NEW-R10-06). |
| **NEW-R9-07**: false positives | BN9-06, BN9-10, BN9-11 still refused; **BN9-13 now passes** | Partly addressed (the BN9-13 docstring case is fixed by the AST check) |

## 2. Round-9 timed-out cases (item 6)

| Case | Result |
|---|---|
| R9-P8 (`(".env",) + ("../e2e/…",)`) | **Refused** (range=1; static R). Round 9 had this as a runtime-True bypass; it is now fixed. |
| R9-V5 (`*EXTRA` star-unpack) | **Refused** (range=1) |
| BN9-07 (`cfg.get('env_file') == '.env'`) | **Passes** (range=0), which is correct |
| R9-LK1, LK2 | Static and range refused. **Windows runtime NOT-RUN:** no Windows host, and the lexical `..` collapse only happens on Windows. |
| R9-LK3 | **Refused** (range=1; `.env` + concatenation is now a non-literal BinOp). **Windows runtime NOT-RUN** for the same reason. |

## 3. Regression check (item 4)

- **Static differential:** 238 cases under 1.5.5 vs 1.5.4 (`diff10.jsonl`).
  - Pre-existing cases from rounds 6–9: **225**.
  - **Cases 1.5.4 refused and 1.5.5 passes: 1, BN9-13.** That is the intended false-positive fix, so there are **0 security regressions among pre-existing cases.**
  - **Newly refused: 29.** That is the 28 R9 repros plus BN8-02, which is a new false positive.
- **New-case regressions: 2, R10-A6 and R10-A9** (see NEW-R10-02). 1.5.4 refused both, and 1.5.5 passes both at all three layers.
- **Benign set:**
  - Still passing: FP5, TL1, BN-01…04, 06, 07, 08, 10, BN8-01, BN8-05, BN9-01…05, 07, 08, 09, 12, 13.
  - Still refused, as before (NEW-R7-08 / R8-04 / R9-07): FP1–FP4, BN-05, 09, 11–16, BN8-03, BN8-04, BN9-06, BN9-10, BN9-11.
  - Newly refused: BN8-02, BN10-01…04.
- **Carried residuals still passing statically, as in round 9:**
  - NEW-R7-04 remainder: R7-J4–J6, Y1–Y3, Y5, X1–X3, L1b, L2b.
  - NEW-R7-06: C1–C4, C6.
  - NEW-R7-07: T1–T3.
  - SR2 is refused by the commit-msg layer, which the static differential does not model; round 9 showed it refused there.
- **Probe-dependent controls** (CO-D, TL3b, SR3, EF1, FE1, OS2): refused statically under 1.5.5. The probe code is byte-identical to 1.5.4.

## 4. False positives: whole tree (item 5)

- **1.5.5 at 1817b17: 8 problems**, the same 8 as before:
  - 7 owner sources (status A, expected against an empty tree);
  - the credential-shaped fixture in `backend/tests/test_memory_audit_sqlite.py` (value withheld).
- **New under 1.5.5: 0.**
- **Upgrade-path note:** 1.5.4 itself would give 11 problems. The three extra are `env-file CLI flag value ')'/'with'/'without'` in `scripts/exec_guard.py`, from the 1.5.5 code text.
  - `basecopy154_on_155.log` confirms that the **1.5.4 rules refuse the 1.5.4 → 1.5.5 diff** (3 problems in `scripts/exec_guard.py`).
  - This is moot for this PR, because base main 7a41563 has no guard and CI takes the bootstrap path.
  - It would block CI's base-copy check if 1.5.4 were ever on main before 1.5.5 (NEW-R10-07).

## 5. New findings (round 10)

All bypasses below use `e2e/flags.txt` = `AI2_ENABLED=1`. `e2e/` is exempt from the env-line rules and is not exported to the probe. All show 0/0/0, meaning commit, push and CI range all pass, unless noted.

| ID | Severity | Finding | Evidence | Suggested fix |
|---|---|---|---|---|
| **NEW-R10-01** | **Medium** (runtime True; edit to config.py, which is CODEOWNERS) | The AST check sees only keywords, dict-literal keys with constant names, assignment and subscript targets, and `AnnAssign`. These shapes evade it:<br>**A1** `Settings.model_config.update([('env_file', '../e2e/flags.txt')])`<br>**A2** `SettingsConfigDict(**{"env_" + "file": …})`. The `**` dict is skipped because it is "judged as a dict literal", but a computed key gives `_name_of` = "".<br>**A3** `model_config = dict([("env_file", …)], extra="ignore")`. Only pyflakes in the commit hook trips, on the unused import. Push and range pass.<br>**A4** `Settings.model_config.__setitem__('env_file', …)` | `runtime10.log`: A1–A4 ai2_enabled True. R10-A5 (`getattr(Settings,'model_config')['env_file']=`) is refused, as it should be. | In backend/ and launcher `.py`:<br>refuse any call on `*.model_config.<method>` (update, setdefault, `__setitem__`, `\|=`);<br>refuse `dict(...)` / `**` with non-constant keys inside a class body or a settings call;<br>refuse any dict key or tuple pair whose **string value** equals an env-source name wherever it appears (`('env_file', x)`);<br>refuse computed dict keys in settings contexts. |
| **NEW-R10-02** | **Medium**, **regression vs 1.5.4** | **A6** `exec('model_config = SettingsConfigDict(env_file="../e2e/flags.txt", extra="ignore")')` in the class body. Runtime: ai2_enabled True (config.py, CODEOWNERS).<br>**A9** `scripts/serve.py`: `subprocess.run('python -m uvicorn app.main:app --env-file ../e2e/flags.txt', shell=True, cwd='backend')`. Runtime: the app sees AI2_ENABLED=1 (scripts/, **not** CODEOWNERS).<br>1.5.4 refused both through its line rule and the CLI regex on `.py`. 1.5.5 removed both for `.py` (`for m in ([] if path.endswith(".py") else _CLI_ENV_FILE…)`). | diff10: r154=R, r155=P; results_r10.jsonl: A6 commit=1 (pyflakes only)/push 0/range 0; A9 0/0/0 | Run the AST check **in addition to** the 1.5.4 line rule and `_CLI_ENV_FILE`, taking the union. Also scan every string constant in the AST for `--env-file` and `env_file\s*=`. Refuse `exec`/`eval`/`compile`/`importlib` with string literals in `backend/app` and the launchers. |
| **NEW-R10-03** | **Medium-High** (shipped launcher; runtime proven; files not in CODEOWNERS) | **uvicorn reads `UVICORN_ENV_FILE`**, because click uses `auto_envvar_prefix="UVICORN"` (uvicorn 0.34.0, `uvicorn/main.py:61`). No rule names it.<br>**U1** Electron spawn env `UVICORN_ENV_FILE: '../e2e/flags.txt'` (`electron/backend_service.js`)<br>**U2** `start.sh export UVICORN_ENV_FILE=…`<br>**U3** `Dockerfile ENV UVICORN_ENV_FILE=…` | `runtime10.log`: `UVICORN_ENV_FILE=../e2e/flags.txt python -m uvicorn` prints "APP sees AI2_ENABLED=1" | Treat `UVICORN_ENV_FILE` (and every `UVICORN_*` option that loads files or apps) as an env-file reference in every config/launcher file. Its value must be on the allow-list. Consider `--env-file`-equivalent env names generically: `UVICORN_ENV_FILE`, `DOTENV_PATH`, `ENV_FILE`. |
| **NEW-R10-04** | Medium (runtime proven for Python and node; launchers not in CODEOWNERS) | NEW-R9-04 is not closed as a class:<br>**A7** `from dotenv import load_dotenv as ld; ld('e2e/flags.txt')` (the function name is not resolved through the import alias)<br>**A8** `load_dotenv(stream=open('e2e/flags.txt'))` (`stream=` is not judged)<br>**J1** JS argv `'--env' + '-file', '../e2e/flags.txt'`<br>**J2** `` `--env-${'file'}`, '../e2e/flags.txt' ``<br>node evaluates both to `["--env-file","../e2e/flags.txt"]` | `runtime10.log`: A7 and A8 AI2_ENABLED=1; J1 and J2 argv shown | Resolve `ImportFrom` aliases (and `import dotenv as d; d.load_dotenv`) to the canonical name. Refuse any `stream=` or positional non-literal in dotenv calls. In JS, refuse any argv element of the electron spawn that is not a plain literal (allow-list the spawn's argv shape), or refuse `-file`/`env-` fragments next to `--` in string concatenations and templates. |
| **NEW-R10-05** | Low-Medium (compose runtime NOT-VERIFIED; not CODEOWNERS) | Compose remains line-anchored:<br>**Y1** `docker-compose.override.yml` = `services: {extra: {extends: {file: e2e/base.yml, service: b}}}` on one line. `_COMPOSE_PULL` needs the key at the start of the line, and compose auto-merges the override file.<br>**Y2** `scripts/up.sh`: `docker compose -f docker-compose.yml `-f` e2e/stack.yml up`, where the overlay's `env_file:` is never judged because `e2e/` is exempt | results_r10.jsonl Y1 and Y2 0/0/0 | Parse compose YAML with `yaml.safe_load` and walk every mapping for `include`, `extends` and `env_file`. Refuse `-f`/`--file`/`COMPOSE_FILE` pointing under `e2e/` or `backend/tests/` in launchers and workflows. Or judge `env_file` in YAML under `e2e/`. |
| **NEW-R10-06** | Low-Medium (needs a config.py edit, which is CODEOWNERS; runtime True) | **SL2** a symlink `backend/.env.example` → `../e2e/flags.txt` with `env_file=".env.example"`. That value is on the allow-list. The symlink blob contains only the path, so no env-line rule sees a gate. The probe export does not include `e2e/`, so the link dangles there. pydantic follows it at runtime → ai2_enabled True. (`backend/.env` itself is refused as a protected path: SL1.) | runtime10.log SL2 True; results_r10.jsonl 0/0/0 | Refuse symlinks (git mode 120000) anywhere in backend/, root and the config surfaces, or at least for allow-listed env file names. Alternatively resolve the link target and judge it. |
| **NEW-R10-07** | Low (false positives from the 1.5.5 rules; none in the current tree) | **BN10-01** `subprocess.run(cmd, **opts)` and **BN10-04** `uvicorn.run(app, **cfg)` are refused ("**unpacking into run()"), because `run` is in `_SETTINGS_CALLS`.<br>**BN10-02** a diagnostics dict `{'env_file': str(p)}` and **BN10-03** `check(env_file=path)` to an unrelated function are refused.<br>**BN8-02** `Set-Item -Path Env:AI2_ENABLED -Value '0'` (a closed value) is now refused by the broad `"Env:GATE` string rule.<br>**Upgrade path:** the 1.5.4 rules refuse the 1.5.5 diff of `scripts/exec_guard.py` (3 CLI false positives on its own source). This is moot while base main has no guard. | diff10.jsonl BN10-*, BN8-02; basecopy154_on_155.log | Limit the `**`-into-`run` rule to `uvicorn.run` (resolved through imports). Accept a closed literal in `Set-Item`/`New-Item`. BN10-02/03 are an acceptable conservative cost, if documented. |

## 6. Residuals carried forward

- **NEW-R7-01:** in-PR defeat of the base copy, by editing ci.yml or poisoning the runner.
  - **Open.** This code change cannot close it. Only an **active owner ruleset or required workflow on `main`** closes it, together with code-owner review (item 5 / OD-3).
  - Until then every finding above can also be shipped by weakening the head guard plus ci.yml in the same PR.
- **NEW-R7-04 remainder** (J4–J6, Y1–Y3, Y5, X1–X3, L1b, L2b), **NEW-R7-06** (C1–C4, C6), **NEW-R7-07** (T1–T3): still open, and confirmed passing statically at 1.5.5.
- **NEW-R7-08 / R8-04 / R9-07 false positives:** open, except BN9-13, which is fixed.
- **Not re-tested; code paths unchanged:**
  - NEW-R7-09 (Windows interpreter order);
  - NEW-R5-05 and NEW-R5-06;
  - forged-ref new-branch;
  - S12 force-push;
  - client `--no-verify`, which is by design and caught only by CI.

## 7. Recommendation for 1.5.6 (small)

1. Restore the 1.5.4 line rule and `_CLI_ENV_FILE` for `.py` **as an additional check** alongside the AST check. This closes NEW-R10-02. Add regression tests for R10-A6 and A9.
2. AST hardening (NEW-R10-01 / R10-04):
   - `model_config` method mutation;
   - `dict([...])` and tuple pairs naming env sources;
   - computed keys;
   - `exec`/`eval`;
   - import-alias resolution for dotenv;
   - `stream=`.
3. `UVICORN_ENV_FILE` (and related env names) as env-file references in all launchers (NEW-R10-03). This one is the most important, because it reaches the shipped Electron backend.
4. Refuse symlinks on config surfaces (NEW-R10-06). Use a YAML-parsed compose check and `-f e2e/…` overlays (NEW-R10-05).
5. Narrow the `run` `**`-splat rule and the `Env:` string rule (NEW-R10-07).
6. Records and HANDOFF should say: "env-file references: literal allow-list, AST for common pydantic shapes; known open shapes listed in QA round 10". Never "closed".

## 8. Limits

- No docker, Windows or GNU make runtime was available. Compose, PowerShell, batch and the Windows `..` semantics are NOT-VERIFIED at runtime. The pydantic, python-dotenv, uvicorn and node proofs were run.
- CI was not re-simulated end to end this round (no ci_sim10). The CI step is unchanged by 1817b17, and only `scripts/exec_guard.py` and its tests changed. Round 9's ci_sim9 shapes still apply, plus the upgrade-path note in NEW-R10-07.
- **How the cases were checked:**
  - Pre-existing cases (225) were re-checked by the static differential, with the probe stubbed.
  - The 28 R9 repros and the 18 R10 cases were run through the real hooks or the real `range`. 22 cases had all three layers; 25 had range only.
  - The 4 BN10 benign cases were judged statically only.
- Scratch shas exist only in `/tmp/qa10x-work`, `/tmp/qa10-diff`, `/tmp/qa10-rt` and `/tmp/qa10x-remote.git`. Re-create them with `python h10.py <ID>` (`RANGE_ONLY=1` optional), `python diff10.py START END`, or `python runtime10.py <IDs>`.
- `/tmp/qa10` is unmodified at 1817b17. Nothing was pushed to GitHub.

## Appendix

`results_table10.md`: per-case table for the R9, R10, BN9, BN10 and BN8-02 cases, with the 1.5.4 and 1.5.5 static results, the layer return codes and the verdict.
