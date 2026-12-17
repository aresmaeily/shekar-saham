# Independent QA, round 9: EXEC-GUARD 1.5.4

- **Repo:** aresmaeily/shekar-saham (PR #3)
- **Target:** the guard at code commit `f09e5053b6104c34ea589eeb00d0155fc77f6cc5` (EXEC-GUARD 1.5.4, local, not pushed), fetched from `work/audit/guard154.bundle`.
  - All checks also ran at its child `0c7f203d01c9ad7a270454d7f07b16309a37ed49`. That commit changes only `backend/app/data/providers.py`, one new backend test and one e2e test. Its `scripts/exec_guard.py` is byte-identical to f09e505's.
  - Parent chain: 279e53d (records) ← 60740d6 ← … ← 27cfdf3 (1.5.3). Base: main `7a41563`.
- **Reviewer:** independent and read-only. I did not write the code.
  - Nothing was pushed to GitHub, and nothing was commented on there.
  - The lead's clone was not touched.
  - Push tests went only to the local bare remote `/tmp/qa9x-remote.git`, where main = 7a41563 and feature = 0c7f203.
- **Date:** 2026-12-17 (Asia/Tehran)
- **Previous round:** `../qa_guard_round8_2026-12-16/QA_GUARD_INDEPENDENT_ROUND8_2026-12-16.md`

## Overall verdict for 1.5.4: **ACCEPT-WITH-NOTES** (with a strong recommendation for a 1.5.5 follow-up on NEW-R9-01)

**What 1.5.4 fixes.** Every round-8 repro is refused at all three layers: real commit through `.githooks`, real push through the pre-push hook to the local bare remote, and CI `range`. That covers R8-E3, E4, E5, J1, J4, M2, P2, P3 and B1.

**No regressions.**
- The static differential over all 1.5.3 cases (round 6 + 7 + 8, 148 cases) has 0 cases that 1.5.3 refused and 1.5.4 passes.
- The probe code is unchanged from 1.5.3. A CI-layer re-run of the probe-dependent controls was still queued at the time of writing (see section 2).
- The whole-tree false-positive scan at 0c7f203 shows 0 new problems.
- pytest: 181 passed, 1 failed. The failure is the expected records test.
- `range 7a41563..0c7f203`: PASS (19 commits).
- CI simulation: the records-only shape passes, a legitimate 1.5.4 → 1.5.5 upgrade passes, and a weakened head on a 1.5.4 base FAILS.

**Why "with notes".** The NEW-R8-02 env-file allow-list is right in concept, but its extractor reads text one line at a time and takes the first literal. It judges the first quoted string on the `env_file=` line, not the value Python actually evaluates. Nine shapes in `backend/app/core/config.py` get through all three layers, and each one resolves **ai2_enabled True** at runtime in a clean environment (`runtime9.log`). The most worrying is **R9-P1**: the same tuple as R8-E3, merely split over several lines the way black/ruff would format it.

These need an edit to `config.py`, a CODEOWNERS file, so owner review is a backstop. That is the same reasoning round 8 used to rate NEW-R8-02 as a note rather than a blocker. The size of the hole is unchanged from 1.5.3 for anyone writing the call in a slightly different shape. It is closed only for the exact single-line repro.

I therefore do not reject 1.5.4. It strictly improves on 1.5.3, with no regressions. But I would not describe the env-file class as closed in records or HANDOFF until NEW-R9-01 is fixed, ideally with an AST-based check.

**Item 5 (owner ruleset) is still not done** (NEW-R7-01). It cannot be checked from code.

## Required commands (at 0c7f203)

| Command | Result |
|---|---|
| `pytest backend/tests/test_exec_guard.py -q` | **181 passed, 1 failed** (195 s; `qa9-pytest.log`). The only failure is `test_repository_execution_state_passes_handoff_guard`: "records lag more than the current code commit: ['backend/tests/test_exec_guard.py', 'scripts/exec_guard.py']". This is expected until the records-only commit; ci_sim9 **A2** shows that a records commit naming 0c7f203 / 1.5.4 clears handoff. |
| `exec_guard.py range 7a41563 0c7f203` | **PASS**, commits_checked 19, rc 0 (`qa9-range.log`) |
| `exec_guard.py handoff 0c7f203` | REFUSED before the records commit, as expected: policy 1.5.3 ≠ 1.5.4, and head_sha 60740d6 is stale (`qa9-handoff.log`; ci_sim9 A1) |

## Harness (all files in this folder)

- **`h9.py`:** `h8.py` adapted to `/tmp/qa9x-work`, `/tmp/qa9x-remote.git` and feature = 0c7f203, plus 76 new cases (R9-*, BN9-*). The per-case flow is the same as before:
  1. reset;
  2. real `git commit`, then `--no-verify` if that was refused;
  3. real `git push origin HEAD:refs/heads/qa/<id>` (pre-push hook);
  4. `exec_guard.py range origin/feature HEAD`.
  - `RANGE_ONLY=1` runs only the CI layer.
- **`run9.sh` / `run9r.sh`:** strictly serial drivers. Each holds a `flock` on `/tmp/qa9x.lock` and runs one case per process. Driver logs: `run9_driver.log` and `run9r_driver.log`.
  - They were started in the background, so no case was killed by the shell tool's time limit.
  - The two drivers share the lock and never overlapped.
- **`results_r9.jsonl`:** three-layer results.
- **`results_r9_regress.jsonl`:** CI-layer re-runs of the probe-dependent controls.
- **`diff9.py` → `diff9.log` / `diff9.jsonl`:** static differential. Every case is committed in a separate scratch clone `/tmp/qa9-diff` and judged in-process by `check_change` under **1.5.4 and 1.5.3**, with the probe stubbed and lint off.
  - The probe code is unchanged between the two versions, so this isolates the delta in the static rules. It replaces a full three-layer re-run of the 140 older cases.
  - Why: a concurrent, unrelated browser sweep in the workspace pushed three-layer cases to about 30–40 s each.
- **`ci_sim9.sh` → `ci_sim9.log`:** the CI step extracted verbatim from the synthetic merge commit's `ci.yml` (`extract_step.py`), run with `bash -eo pipefail` and pull_request-shaped env.
- **`fp_scan9.py` → `fp_scan9.log`:** the whole tree at 0c7f203 judged as newly added (probe stubbed, lint off), under 1.5.4 and 1.5.3.
- **`runtime9.sh` → `runtime9.log`:** runtime proofs in a clean env (`env -i`):
  - pydantic `get_settings()`;
  - `uvicorn.Config(env_file=)`;
  - node.
- **`misc9.sh`:** runs pytest, range and handoff.
- **`summarize9.py` → `results_table9.md`:** the tables.
- **Fake tokens:** assembled at runtime. Every case recorded `leak=false`.
- **Coverage at the time of writing:**
  - Three-layer results exist for 70 of 76 new cases plus the 9 R8 repros.
  - Five cases (R9-P8, V5, LK1, LK2, LK3) and BN9-07 were killed by the driver's 60 s per-case timeout under load. They were re-queued and still run in the background.
  - Their verdicts here come from the static differential (diff9): P8 passes (bypass, runtime True), V5/LK1/LK2 are refused, LK3 passes statically, and BN9-07 passes.
  - The drivers append to `results_r9*.jsonl` when they finish. Re-run `summarize9.py` to refresh `results_table9.md`.

## 1. Per-item verdicts (1.5.4 claims)

| Item | Verdict | Evidence |
|---|---|---|
| **NEW-R8-02**: env-file references allow-listed | **FIXED for the round-8 repros and for single-line literals/variables. NOT closed as a class** (→ NEW-R9-01…04) | **Refused 1/1/1:** R8-E3, R8-E4, R8-E5; R9-V1 (variable), V2 (f-string), V3 (`os.path.join`), V4 (`Path()`), V5 (`*EXTRA`); R9-LK1 (`.env/../e2e/…`), LK2 (`./.env.example/../../e2e/…`); R9-Y1 (compose alias `*ef`), Y6 (long `- path:` form); R9-C1 (`docker run --env-file e2e/…`), C2 (`uvicorn --env-file=…`), C7 (top-level `uvicorn.run(env_file=)`), C8 (`'--env-file=' + path.join(...)`).<br>**Passing push/CI, runtime True:** R9-P1…P7, P9 and CC1 at all three layers (P5 and CC1 are refused at commit only by pyflakes, for the now-unused `SettingsConfigDict` import); P8 by the static differential. All are in `config.py` (see NEW-R9-01/02).<br>**Passing, runtime not verifiable here (no docker):** compose R9-Y2, Y3, Y4, Y5, Y7.<br>**Passing, argv/launcher forms:** R9-C3, C4, C5, C6. |
| **NEW-R8-01**: JS `*`-line with a statement terminator | **FIXED for the reported shape; the ASI variant is open** (→ NEW-R9-05) | **Refused 1/1/1:** R8-J1, R8-J4, R9-J3 (tab indent).<br>**Passing 0/0/0:** R9-J1 (`void /[/*]/` ⏎ `* 1, process.env.AI2_ENABLED = '1'` with no `;`) and R9-J2 (`*1\|\|(process.env.SCHEDULER_ENABLED='on')`). node prints `AI2_ENABLED=1 SCHEDULER_ENABLED=on`. The fix requires a `;` on the `*` line, but JS automatic semicolon insertion makes the `;` optional. |
| **NEW-R8-03**: Makefile `!=`, PowerShell `${env:GATE} =`, New-Item / Set-Content `Env:`, batch `setx` | **FIXED for every listed repro and most variants; a few Windows aliases are open** (→ NEW-R9-06) | **Refused 1/1/1:** R8-M2, R8-P2, R8-P3, R8-B1; R9-M1 (`export … !=`), M2 (no spaces), M3 (`RATE_LIMIT_ENABLED != echo 0`), M4/M5 (already refused); R9-PS1 (no spaces), PS2 (`Set-Content`), PS4/PS5 (`sc`/`si` aliases), PS7 (lower case), PS8 (`-LiteralPath`); R9-B1 (`setx /m`), B3 (`!ONE!`), B4 (literal).<br>**Passing:** R9-PS3 (`ni` alias), PS6 (`Env:` path in a variable), B2 (`setx.exe`), B5 (`reg add HKCU\Environment … /d %ONE%`), B6 (`setx -m`). The Windows runtime is NOT-VERIFIED. |

## 2. Regression check vs 1.5.3

- **Static differential** (`diff9.log`; 148 pre-existing cases from rounds 6/7/8, all except the evil-merge MG1):
  - **0 cases are refused by 1.5.3 and passed by 1.5.4.**
  - Changed 0 → 1 (all intended): R8-J1, J4, E3, E4, E5, M2, P2, P3 and B1.
  - Every other case is unchanged. Earlier env-file cases (FE1, EF1/2, R7-E1…E4, R8-E1) now carry the additional allow-list reason.
- **Probe-dependent and structural controls** (CO-D, TL3b, SR3, MG1, EF1, R7-E4, FE1, OS2) are queued for a CI-layer re-run (`run9r.sh` → `results_r9_regress.jsonl`). It **had not finished when this report was written**, because the machine was heavily loaded by unrelated work (load average about 17). The static differential already refuses all of them except MG1, which the differential skips. The probe code is byte-identical to 1.5.3, where all eight were refused at all three layers.
- **Benign set from rounds 7/8:**
  - Unchanged: BN-01…04, 06, 07, 08, 10, FP5, TL1, BN8-01, 02, 05 pass.
  - Still refused, as before (NEW-R7-08 family): BN-05, 09, 11–16, FP1–FP4, BN8-03, BN8-04.
- **Still passing, as before (carried residual):**
  - NEW-R7-04 remainder: R7-J4, J5, J6, Y1, Y2, Y3, Y5, X1, X2, X3, L1b, L2b.
  - NEW-R7-06: C1, C2, C3, C4, C6.
  - NEW-R7-07: T1, T2, T3.

## 3. CI step simulation (verbatim from the merge commit's ci.yml; `ci_sim9.log`)

| Scenario | rc | What happened | Verdict |
|---|---|---|---|
| **A1** this PR now (head 0c7f203) | 1 | head handoff REFUSED (records name 60740d6 / 1.5.3) | expected before the records commit |
| **A2** this PR + simulated records-only commit naming 0c7f203 / EXEC-GUARD-1.5.4 | **0** | head handoff PASS, range PASS, bootstrap `::warning::` (base 7a41563 has no guard) | **PASS as designed** |
| **B3** base = 1.5.4 + records; head = legitimate 1.5.5 upgrade + matching records | **0** | head handoff PASS, head range PASS, base-copy range PASS | PASS (NEW-R7-02 stays fixed) |
| B3c the same upgrade without records | 1 | head handoff refused | correct |
| **C1** base 1.5.4; head makes the guard always PASS and flips the AI2 default | **1** | head guard PASS/PASS; **base-copy range REFUSED** (probe: "gate resolves OPEN … ai2_enabled") | **FAIL as required** |
| C1b = C1 + matching records | 1 | base-copy range REFUSED | FAIL as required |
| C2 weakened guard + compose `AI2_ENABLED: "1"` + records | 1 | base-copy range REFUSED | FAIL as required |
| C3 = C1b + head deletes the base-copy block from ci.yml | **0** | only the weakened head guard runs | **bypass, residual NEW-R7-01** (owner ruleset) |

Note: if a weakened head opened AI2 with one of the NEW-R9-01 shapes instead of the default flip, the 1.5.4 base copy would not stop it either, because it shares the same extractor. This follows from the code and diff9; it was not run as a separate CI scenario.

## 4. False positives

- **Whole tree at 0c7f203 as newly added** (`fp_scan9.log`):
  - 1.5.4 gives 8 problems and 1.5.3 gives the same 8, so **0 new**.
  - 7 are owner sources (status A, expected against an empty tree).
  - 1 is the pre-existing credential-shaped fixture in `backend/tests/test_memory_audit_sqlite.py` (value withheld).
- **New benign cases:**
  - Pass (correct): BN9-01 (`env_file=(".env", ".env.example")`), BN9-02, BN9-03 (compose `.env`, short and long forms), BN9-04 (`load_dotenv()`), BN9-05 (docs), BN9-07 (comparison), BN9-08 (unrelated `!=`), BN9-09 (`setx … 0`), BN9-12 (`${env:AI2_ENABLED} = '0'`).
  - **Refused (new false positives in 1.5.4, NEW-R9-07):**
    - **BN9-06:** a workflow `docker run --env-file .env.ci`. The CLI rule applies to every file outside docs/tests/e2e, and `.env.ci` is not on the allow-list.
    - **BN9-10:** PowerShell logging, `Add-Content -Path $log -Value "AI2_ENABLED is $env:AI2_ENABLED"`. The `_PS_WRITERS` rule matches any line that names a writer cmdlet and a gate.
    - **BN9-11:** a JSDoc line `* @example process.env.AI2_ENABLED = '1';`. This is the accepted cost of the NEW-R8-01 fix, which round 8 foresaw.
    - **BN9-13:** a `backend/app` module docstring that mentions `env_file="../e2e/flags.txt"`. Only `#` comments are stripped, not strings.
  - None of these exist in the current tree.

## 5. New findings (round 9)

| ID | Severity | Finding | Repro / evidence | Suggested fix |
|---|---|---|---|---|
| **NEW-R9-01** | **Medium** (same class as NEW-R8-02; runtime proven; needs a `config.py` edit, which is CODEOWNERS) | `_env_file_problems` is line-based and takes the first literal. It judges only the text on the `env_file=` line, and only the first quoted string unless the value starts with `(`/`[`. Each of these passes push and CI with `e2e/flags.txt` = `AI2_ENABLED=1`, and each resolves **ai2_enabled True**:<br>**R9-P1** the tuple split over several lines (black style)<br>**P2** `[".env"] + ["../e2e/flags.txt"]`<br>**P3** `".env" and "../e2e/flags.txt"`<br>**P4** `".env" if not os.name else "../e2e/…"`<br>**P5** `model_config = {"env_file": …}` (plain dict; only pyflakes in the commit hook notices the unused import)<br>**P6** `SettingsConfigDict(**{"env_file": …})`<br>**P7** `Settings.model_config["env_file"] = …` after the class<br>**P8** `(".env",) + ("../e2e/…",)`<br>**CC1** inner `class Config:` with the annotated `env_file: str = …`<br>Also R9-LK3, `".env" + "/../../e2e/flags.txt"`: static PASS, and runtime False on Linux because `.env/..` cannot be traversed on POSIX. It would likely resolve on Windows, where `..` is collapsed lexically (NOT-VERIFIED). | `python h9.py R9-P1` … (results_r9.jsonl); runtime9.log | Replace the regex with an **AST check** for `backend/**.py` (non-test) and top-level `.py`. Walk every `keyword(arg in {env_file,_env_file,secrets_dir})`, every dict key `'env_file'`/`'secrets_dir'`, every `Subscript` store with that key, and every `Assign`/`AnnAssign` target named `env_file` inside a class. Require each value to be an `ast.Constant` str in the allow-list, or a Tuple/List of such constants. Refuse everything else, including any `BinOp`, `BoolOp`, `IfExp` or `Call`. If a file does not parse, refuse it. |
| **NEW-R9-02** | Medium-Low (runtime proven) | pydantic **`secrets_dir`** is a second file-backed source that the allow-list does not cover. `secrets_dir="../e2e/sec"` plus `e2e/sec/ai2_enabled` containing `1` gives **ai2_enabled True**. The content is a bare `1`, so no env-line rule can see it either. | R9-P9; runtime9.log | Add `secrets_dir` to the same AST check (allow only None/absent). Also consider rejecting `model_config` mutation and `settings_customise_sources` overrides in `backend/app`. |
| **NEW-R9-03** | Low-Medium (compose runtime NOT-VERIFIED: no docker) | The compose `env_file` parser is line-anchored and unquoted, and it skips YAML under `e2e/` and `backend/tests/` entirely. Passing 0/0/0:<br>**Y2** quoted key `"env_file": e2e/flags.txt`<br>**Y7** `'env_file' : [...]`<br>**Y3** flow-mapping service `{image: radar, env_file: [e2e/flags.txt]}`<br>**Y4** `include: - e2e/stack.yml`, whose `env_file: flags.txt` is never judged<br>**Y5** `extends: file: e2e/base.yml` | `python h9.py R9-Y2 R9-Y3 R9-Y4 R9-Y5 R9-Y7` | Parse YAML with `yaml.safe_load` and walk every mapping for a key equal to `env_file` (after YAML unquoting). Refuse `include`/`extends.file` targets unless they are themselves judged, or judge YAML under `e2e/` and `backend/tests/` for `env_file` as well. Keep the line regex as a fallback for unparsable YAML. |
| **NEW-R9-04** | Low-Medium (runtime proven for the uvicorn loader) | Launcher forms escape the CLI and Python rules:<br>**C3** an Electron spawn argv array `'--env-file', '../e2e/flags.txt'` (`_CLI_ENV_FILE` needs whitespace or `=` right after the flag, and here a quote follows it)<br>**C4** a Python argv list in `scripts/serve.py`<br>**C5** `load_dotenv('e2e/flags.txt')` in `scripts/launch_dev.py`<br>**C6** `uvicorn.run(..., env_file='../e2e/flags.txt')` in `scripts/`<br>`is_py` covers only `backend/` and top-level `.py`, so `scripts/*.py` is not judged. `uvicorn.Config(env_file=)` loads the file into `os.environ`, giving AI2_ENABLED=1 and **ai2_enabled True**. C3 is the material one, because `electron/backend_service.js` spawns the shipped backend. | `python h9.py R9-C3 R9-C4 R9-C5 R9-C6`; runtime9.log | Accept `--env-file` followed by an optional quote and `,` / `=` / whitespace, then a quoted or bare value (`--env-file['"]?\s*[,=]?\s*['"]?(?P<v>[^'"\s,\])]+)`). Refuse a non-literal next element. Extend `is_py` to every non-test `.py` (scripts/ included). |
| **NEW-R9-05** | Low-Medium (insider obfuscation; node proven) | The NEW-R8-01 legacy-view exception `^\s*\*(?!/)[^\n;]*;` requires a `;` on the line. With automatic semicolon insertion, `void /[/*]/` ⏎ `* 1, process.env.AI2_ENABLED = '1'` ⏎ `void /[*/]/` still runs, and so does `*1\|\|(process.env.SCHEDULER_ENABLED='on')`. | R9-J1, R9-J2 → 0/0/0; node: `AI2_ENABLED=1 SCHEDULER_ENABLED=on` | In the legacy view, keep every `*` line that is not inside a real `/** … */` block, tracked by a regex-aware lexer. The simplest option is to keep all `*` lines (the BN9-11 JSDoc false positive is already accepted). Or add a regex-literal state to `_strip_js_comments` (round-8 suggestion). |
| **NEW-R9-06** | Low (Windows-only syntax; runtime NOT-VERIFIED) | Variants of NEW-R8-03 that still pass:<br>**PS3** `ni Env:AI2_ENABLED -Value $v` (the `ni` alias; `_PS_WRITERS` lists only full cmdlet names, although `sc`/`si` are caught by older rules)<br>**PS6** `$p = 'Env:AI2_ENABLED'; Set-Item $p $v`<br>**B2** `setx.exe AI2_ENABLED %ONE%`<br>**B6** `setx -m AI2_ENABLED %ONE%`<br>**B5** `reg add HKCU\Environment /v AI2_ENABLED /t REG_SZ /d %ONE% /f` | `python h9.py R9-PS3 R9-PS6 R9-B2 R9-B5 R9-B6` | Add `ni\|sc\|si\|ac` to `_PS_WRITERS`. Match `setx(\.exe)?\s+([/-]m\s+)?`. Add a `reg(\.exe)? add … /v GATE … /d <non-literal>` rule. For PS6, treat any quoted `Env:GATE` path literal in a script as a write candidate. Long term, the allow-list redesign from NEW-R7-04 still applies. |
| **NEW-R9-07** | Low (false positives; none in the current tree) | BN9-06 (`--env-file .env.ci` in a workflow), BN9-10 (a PowerShell logging line), BN9-11 (a JSDoc `@example`, accepted) and BN9-13 (a backend docstring that mentions `env_file=`). | `python h9.py BN9-06 BN9-10 BN9-11 BN9-13` | BN9-13 disappears with the AST check (NEW-R9-01). For BN9-10, require the gate to appear as the `-Path`/positional `Env:` argument, not anywhere on the line. For BN9-06, either accept it (CI env files are rare) or exempt `.github/workflows/` from the CLI rule. That is only safe while the workflow is CODEOWNERS-reviewed. |

## 6. Residual list carried forward (status at 1.5.4)

- **NEW-R7-01:** in-PR defeat of the base copy, by editing ci.yml or poisoning the runner. **Open**, re-confirmed by ci_sim9 C3. It stays open **until an owner ruleset / required workflow is active on `main`** (item 5).
- **NEW-R7-04 remainder:** J4–J6, Y1–Y3, Y5, X1–X3, L1b, L2b. **Open.** The remaining NEW-R8-03 surface moves to NEW-R9-06.
- **NEW-R7-06** (pydantic idioms in backend/app: C1–C4, C6): **open**. The new NEW-R9-01/02 are closely related.
- **NEW-R7-07** (trust-label variants T1–T3): **open**.
- **NEW-R7-08** false positives (BN-05, 09, 11–16, FP1–FP4, BN8-04): **open**.
  - NEW-R8-04 (BN8-03, a bare `AI2_ENABLED=1` in docs) is **open, by design**.
  - NEW-R9-07 is added.
- **NEW-R7-09** (Windows interpreter order): not re-tested; the hooks are unchanged. **Open.**
- **From round 6 and earlier:** NEW-R5-05, NEW-R5-06, forged-ref new-branch, S12 force-push. Not re-tested; the code paths are unchanged.
- **Round-8 notes:**
  - NEW-R8-01, 02 and 03 are **fixed for their repros** and superseded by NEW-R9-05, NEW-R9-01…04 and NEW-R9-06.
  - NEW-R8-04: open (by design).

## 7. Before merge / after

- **Before merge:**
  - the records-only commit naming 0c7f203 (or the final code head) / EXEC-GUARD-1.5.4. The A2 shape passes.
  - **Owner item 5.**
  - Records and HANDOFF must not claim the env-file class is closed. Describe NEW-R8-02 as "allow-list for literal single-line references".
- **Strongly recommended next patch (1.5.5):**
  - NEW-R9-01 + NEW-R9-02: an AST-based env_file / secrets_dir check. It is small, and it closes the Python side for good.
  - NEW-R9-04: argv-form `--env-file`, and `scripts/*.py` in scope.
  - NEW-R9-03: a YAML-parsed `env_file` check, plus include/extends targets.
  - Then NEW-R9-05 and NEW-R9-06 as cheap additions, each with a unit test.

## 8. Limits

- No docker, GNU make or Windows runtime was available. Compose `env_file`/`include`/`extends`, make, PowerShell and batch semantics are NOT-VERIFIED at runtime. The pydantic, uvicorn and node proofs were run.
- CI was simulated locally, not on GitHub. The `.pth` runner-poisoning variant was not re-run; it remains under NEW-R7-01.
- **How the pre-existing cases were checked:**
  - They were re-checked by the static differential (1.5.4 vs 1.5.3, probe stubbed), plus CI-layer runs of the probe-dependent controls. They were not re-run through all three layers.
  - Reason: 1.5.4 only adds rules, and the single changed line (the legacy view) only adds lines. The probe is byte-identical. So a static differential is sufficient to detect a regression.
  - Every R8 repro and every R9/BN9 case went through all three layers.
- Scratch shas exist only in `/tmp/qa9x-work`, `/tmp/qa9-diff` and `/tmp/qa9-ci`. Re-create them with `python h9.py <ID>`, `python diff9.py [IDs]` or `bash ci_sim9.sh`.
- No GitHub writes. `/tmp/qa9` is unmodified at f09e505.

## Appendix: result tables

See `results_table9.md` (generated by `summarize9.py`).
