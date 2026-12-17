# Independent QA, round 11b: EXEC-GUARD 1.5.7 (narrow re-check)

- **Repo:** aresmaeily/shekar-saham, branch `exec/six-agent-2026-12-11`.
- **Target:** HEAD `81736ceb129b4b190a511a2562f9846daff1dce2` (1.5.7). Its parent is `cc0bcc3`, the 1.5.6 commit that round 11 reviewed.
  - Cloned from `work/audit/guard157_full.bundle` into `/tmp/qa11b`.
  - HEAD was verified. The clone has 0 uncommitted changes after the review.
- **Scope of the change:** the 1.5.7 commit touches 2 files:
  - `scripts/exec_guard.py`, with 13 lines changed;
  - `backend/tests/test_exec_guard.py`, with 7 new tests.
- **Read-only:** this review made no changes to the lead's clone (`work/shekar-saham`) and pushed nothing to GitHub.
  - The lead's clone is at 81736ce with a clean `git status`.
  - During this run its `data/` runtime files (db, cache) changed, together with `work/evidence/20261217/battery_81736ce.log`. That was not this review, which did no writes there; it looks like the lead's own battery running at the same time.
- **Where the tests ran:** push tests went only to the local bare remote `/tmp/qa11bx-remote.git` (main = 7a41563, feature = 81736ce).
- **Harness:** round 11's harness, reused and extended (files listed below).
- **Date:** 2026-12-17 (Asia/Tehran).

## Verdict: **ACCEPT-WITH-NOTES** (the guard is not claimed secure)

**Why accept.**
- **The blocking round-11 regression, NEW-R11-03, is closed.**
  - R11-F4 and R11-F3 are now refused at all three layers (commit, push, CI range): 1/1/1.
  - Three new variants of the same defect are refused the same way: `""` prefix, `=''` prefix, and `'--env-file=' + p`.
- **Differential across 271 cases** (all round 6–11 cases plus 10 new 11b cases), 1.5.7 vs 1.5.6:
  - **0 cases went from refused to passing.**
  - 0 pre-existing security cases were lost.
  - Against 1.5.4 and 1.5.5, the only cases 1.5.7 passes that an older version refused are the two already known:
    - BN10-01, an intended false-positive fix;
    - R11-SELF, the documented self-exemption (NEW-R11-07).
- **pytest:** 238 passed, 1 failed. The failure is the expected records-lag test, and 238 = 231 + the 7 new tests.
- **Range check:** PASS over 23 commits.
- **Whole-tree false-positive scan:** the same 8 problems as before, 0 new.

**Notes that keep this from a plain ACCEPT.**
1. **New finding NEW-R11B-01.** The CLI flag is still only matched when it is spelled out literally and followed by whitespace or `=`.
   - In `start.sh` it passes in three simple ways, each proven at runtime:
     - a quoted flag, `"--env-file" ../e2e/flags.txt`;
     - the flag in a variable followed by `;`;
     - an empty-quote split, `--env-fil''e`.
   - In `.py`, a command string that **ends** in the flag (`'... --env-file' + ' ' + p`) also passes.
   - None of these is a 1.5.7 regression: 1.5.4, 1.5.5 and 1.5.6 all pass them too. They are the same family as the known-open R11-02 and R11-03.
   - **Severity: Medium-High.** `start.sh` is the shipped launcher and is not in CODEOWNERS.
2. **One new benign refusal (Low).** The empty-value rule refuses a `README.md` table row `| --env-file | … |`. 1.5.6 passed it.
3. **All round-11 open findings are still present** (§4). NEW-R7-01 is still open; only an active owner ruleset closes it.

## 1. Required commands

| # | Command | Result |
|---|---|---|
| 1 | `cd backend && /tmp/venv-ss/bin/python -m pytest tests/test_exec_guard.py -q` (separate clone `/tmp/qa11b-pt` at 81736ce) | **238 passed, 1 failed in 60.85 s** (`qa11b-pytest.log`).<br>The only failure is `test_repository_execution_state_passes_handoff_guard`: "records lag more than the current code commit: ['backend/app/data/providers.py', 'backend/tests/test_exec_guard.py', 'backend/tests/test_p1_provider_error_classification.py']". This is expected.<br>All 7 new tests pass: `test_R11_03_cli_quote_and_empty_value_refused` ×4 and `test_R11_03_allow_listed_cli_values_pass` ×3. |
| 2 | `/tmp/venv-ss/bin/python scripts/exec_guard.py range 7a41563968dc5ac5d57f5f3d7ac3a674e735ee58 HEAD` | **PASS**, commits_checked **23**, problems [], rc 0, 16 s (`qa11b-range.log`).<br>policy_version "EXEC-GUARD-1.5.7 (2026-12-17, round-11 NEW-R11-03 CLI quote/empty-value regression; …)". |

## 2. NEW-R11-03 re-tested (item 3)

**What changed in 1.5.7.**
- The regex is now `_CLI_ENV_FILE = --env-file(?:\s*=\s*|\s+)(?P<v>["'`]*[^\s;&|"'`)\],]*)`.
- Any run of leading quotes is consumed, and an **empty** value is refused with the message "without a literal path (variable / concatenation)".
- Both CLI passes now strip backticks as well.

**Results.** "3L" means real commit, real push through the pre-push hook, and CI range, as return codes. A non-zero code means refused.

| Case | Shape | 1.5.4 / 1.5.5 / 1.5.6 / **1.5.7** (static) | 3L at 1.5.7 | Result |
|---|---|---|---|---|
| R11-F4 | `start.sh … --env-file ''../e2e/flags.txt` | R / R / P / **R** | 1/1/1 | **FIXED** |
| R11-F3 | `scripts/serve.py` `'… --env-file ' + '../e2e/flags.txt'` | R / P / P / **R** | 1/1/1 | **FIXED** |
| R11B-01 | `start.sh --env-file ""../e2e/flags.txt` | R / R / P / **R** | 1/1/1 | fixed (variant) |
| R11B-02 | `start.sh --env-file=''../e2e/flags.txt` | R / R / P / **R** | 1/1/1 | fixed (variant) |
| R11B-03 | `.py` `'--env-file=' + p` | R / P / P / **R** | 1/1/1 | fixed (variant) |
| BN11B-01 | `start.sh --env-file ".env"` (allow-listed) | P / P / P / **P** | 0/0/0 | correct pass |

- **Runtime:** F4 still makes the stub app see AI2_ENABLED=1 when executed (`runtime11b.log`, control line). That only confirms the shape was dangerous; it is now refused before runtime matters.
- **Code reading:** the self-exemption at `exec_guard.py:179` is unchanged (path-exact `scripts/exec_guard.py`).

## 3. Regression differential (item 4)

**Method.**
- `diff11b.py` committed each case in a scratch clone with origin/feature = 81736ce.
- Each case was judged in-process by `check_change` under **1.5.7 (81736ce), 1.5.6 (cc0bcc3), 1.5.5 (1817b17) and 1.5.4 (f09e505)**.
- The runtime probe was stubbed and lint was off.
- 271 cases ran: 261 from round 11 plus 10 new 11b cases (the merge case is skipped as before). There were 0 harness exceptions.
- Outputs: `diff11b.jsonl` and `diff11b_analysis.log`.

**Results.**
- **1.5.6 refused, 1.5.7 passes: none (0).** No security loss.
- **1.5.6 passed, 1.5.7 refuses: 7 cases.**
  - 5 intended: R11-F3, R11-F4, R11B-01, R11B-02, R11B-03.
  - 2 benign, now refused:
    - **BN11B-02** (new false positive): a `README.md` markdown table row `| --env-file | not used by this project |`. The value is empty, so the new empty-value rule fires. 1.5.4, 1.5.5 and 1.5.6 all passed it.
    - **BN11B-03**: `scripts/tool.py` `'--env-file ' + ENV` with `ENV = '.env'` (an allow-listed name reached by concatenation). This is fail-closed by design, and 1.5.4 refused it too. Acceptable, but should be documented.
- **Both versions refuse, with different messages: 1 case.** R9-C8 (electron) now also gets the empty-value message. It was already refused.
- **Refused by 1.5.4 or 1.5.5, passed by 1.5.7:** only BN10-01 (intended) and R11-SELF (documented self-exemption). These are unchanged from round 11.
- **Expected-refuse cases that still pass at 1.5.7:** exactly the round-11 residual set, plus the four new R11B-04 to R11B-07 cases.
  - Round-11 residual set: SR2, NEW-R7-04 remainder, NEW-R7-06 C2–C4, NEW-R7-07 T1–T3, R11-01/02/04/05/06/07.
  - R11B-04 to R11B-07 are covered in §5.
- **Expected-pass cases that are refused at 1.5.7:** the round-11 long-standing false-positive set plus BN9-13 and BN11-02 (both R11-08), with **BN11B-02 and BN11B-03 added**.
  - Round-11 false-positive set: FP1–4, BN-05, 09, 11–16, BN8-02, 03, 04, BN9-06, 10, 11, BN10-02, 03, 04.

## 4. Round-11 open findings: still present (item 6)

**None of these is claimed closed.** Each is confirmed by the 1.5.7 static result in `diff11b.jsonl`. 1.5.7 does not touch these code paths.

| Finding | Evidence at 1.5.7 | Status |
|---|---|---|
| NEW-R11-01: uvicorn env-file variable name built in pieces | R11-E1, E2, E3: P | **open** |
| NEW-R11-02: flag assembled in code | R11-F1, F2, F5, F6: P | **open**. It also extends to shell (NEW-R11B-01). |
| NEW-R11-04: env file set in a helper module imported by config.py | R11-H1, H2: P | **open** |
| NEW-R11-05: shell sources the fixture, or copies it to `.env` | R11-S1, S2: P | **open** |
| NEW-R11-06: YAML key spellings | R11-Y1, Y2, Y3: P (R11-Y4 control still R) | **open** |
| NEW-R11-07: self-exemption of `scripts/exec_guard.py` | R11-SELF 3L 0/0/0; R11-SELF2 control R | **open**. The exemption is unchanged and path-exact. |
| NEW-R11-08: false positives | BN9-13 R, BN11-02 R | **open**, with BN11B-02 added |
| NEW-R7-01: in-PR defeat of the base copy | Not testable locally. CODEOWNERS and `.github/` are unchanged in cc0bcc3..81736ce. | **open.** Only an active owner ruleset or required workflow on `main` with "Require review from Code Owners" closes it (OD-3). Whether a ruleset is active on GitHub was not checked (read-only, no GitHub access). |
| NEW-R7-04 remainder, NEW-R7-06 C2–C4, NEW-R7-07 T1–T3, SR2 | Pass statically, as in round 11 | **open** |

## 5. New findings (round 11b)

All of these use `e2e/flags.txt` = `AI2_ENABLED=1`.

**Runtime method (`runtime11b.py` → `runtime11b.log`):**
- a clean environment;
- uvicorn 0.34 with a stub app that prints what it sees and exits;
- **the real backend was never started**;
- baseline with no flag: the stub app sees `AI2_ENABLED=None`.

| ID | Severity | In CODEOWNERS? | Finding | Evidence | Suggested fix |
|---|---|---|---|---|---|
| **NEW-R11B-01** | **Medium-High**: shipped launcher, runtime proven, but **not a regression** (1.5.4–1.5.7 all pass these) | No (`start.sh`) | The CLI regex requires the literal `--env-file` followed by whitespace or `=`. Shell quoting defeats it:<br>**R11B-04** `"--env-file" ../e2e/flags.txt` (quote right after the flag)<br>**R11B-06** `F=--env-file;` then `… $F ../e2e/flags.txt`<br>**R11B-07** `--env-fil''e ../e2e/flags.txt` | 3L at 1.5.7: R11B-04 **0/0/0**, R11B-06 **0/0/0**, R11B-07 **0/0/0**.<br>Runtime: all three print "APP sees AI2_ENABLED=1". | In shell launchers, tokenise each line with `shlex` (posix) before matching, so that quotes are removed and words are joined. Refuse the flag token, with or without `=`, unless the **next token** is an allow-listed name. Refuse a bare `--env-file` assigned to a variable. Better still, pin the `start.sh` uvicorn line to an exact allow-listed shape (round-11 recommendation 2). |
| **NEW-R11B-02** | **Medium**: runtime proven; not a regression | No (`scripts/`) | In `.py`, a string constant that **ends** in the flag, with the path appended later, is not matched: `cmd = 'python -m uvicorn app.main:app --env-file'` then `subprocess.run(cmd + ' ' + p, shell=True)`. The regex needs a trailing space or `=` inside the same string. | **R11B-05** 3L: commit 1 (*pyflakes only*, an unused import in the case text), push 0, range 0. Runtime: "APP sees AI2_ENABLED=1". | Round 11 already suggested this: in `.py`/`.js`, refuse any string constant whose stripped text ends with the flag (optionally followed by `=`). Better, constant-fold the string BinOps before matching. |
| **NEW-R11B-03** | **Low**: false positive; nothing like it in the current tree | n/a | The empty-value rule refuses prose and table cells in non-`docs/` markdown: **BN11B-02** `README.md` row `\| --env-file \| … \|`. Also, **BN11B-03** (an allow-listed name reached by concatenation) is refused. That is fail-closed by design, and 1.5.4 also refused it. | BN11B-02 3L 1/1/1; 1.5.6 passed it. BN11B-03 3L 1/1/1. | Exempt `*.md`, `*.rst` and `*.txt` outside runtime dirs from the CLI second pass (same fix as R11-08). Document BN11B-03 as an accepted fail-closed false positive. |

## 6. Whole-tree false-positive scan (item 5)

`fp_scan11b.py` → `fp_scan11b.log` judges the whole tree at 81736ce as newly added. The probe was stubbed and lint was off.

- **1.5.7: 8 problems; 1.5.6: 8 problems. New 0, gone 0.**
  - 7 are immutable owner sources (status A against an empty tree, expected).
  - 1 is the credential-shaped fixture in `backend/tests/test_memory_audit_sqlite.py`. Its value is withheld.
- **Upgrade path:** the `cc0bcc3..81736ce` diff gets **0 problems under both the 1.5.6 and 1.5.7 rules**.

## 7. Recommendation for 1.5.8 (non-blocking)

1. **NEW-R11B-01/02:**
   - Tokenise shell launchers with `shlex` before matching the flag.
   - In code, refuse constants that end with the flag.
   - Preferably pin the `start.sh` and Electron uvicorn invocation and environment to an allow-listed shape, and unset `UVICORN_*`. This also closes most of R11-01 and R11-02.
   - Add R11B-04 to R11B-07 as regression tests.
2. **NEW-R11B-03 and R11-08:** exempt markdown and text outside runtime directories from the CLI and variable-name rules.
3. **Unchanged from round 11:**
   - strict config.py and helper modules (R11-04);
   - a YAML-parsed compose check (R11-06, R7-04);
   - pin the self-exemption by blob sha (R11-07);
   - extend CODEOWNERS to `/start.sh`, `/electron/`, `/Dockerfile`, `/docker-compose*.yml` and `/backend/app/core/`;
   - **the owner should activate the ruleset (NEW-R7-01).**
4. Records and HANDOFF should keep saying that the env-file source class is **known-open**, listing the shapes from rounds 10–11b. They should never say "closed".

## 8. Limits

- **Scope:** bounded to about 15 minutes. This was a narrow re-check of the 1.5.7 delta only.
- **How the cases were checked:**
  - Pre-existing round 6–11 cases were checked by the static differential only, with the probe stubbed.
  - 3L was run for 13 cases: R11-F3, R11-F4, R11-SELF, R11B-01 to R11B-07, and BN11B-01 to BN11B-03.
  - Round-11 range-only cases were not re-run at 3L. Their static verdicts match round 11.
- **Runtime:** runtime proofs used bash, uvicorn and a stub app only. No docker, Windows, or real backend.
- **Not checked:**
  - GitHub ruleset or branch-protection state (no GitHub access by design);
  - client `--no-verify`, force-push, forged-ref, and NEW-R7-09, R5-05 and R5-06, because those code paths are unchanged.
- **Scratch locations:** `/tmp/qa11b`, `/tmp/qa11b-pt`, `/tmp/qa11bx-work`, `/tmp/qa11bx-remote.git`, `/tmp/qa11b-diff{,1..6}`, `/tmp/qa11b-fp`, `/tmp/qa11b-rt`.
- **How to reproduce:**
  - `python h11b.py <ID>…` (exact IDs; `RANGE_ONLY=1` optional);
  - `DIFFW=<clone> python diff11b.py START END`;
  - `python analyze11b.py`;
  - `python runtime11b.py`;
  - `fp_scan11b.py`, run from `/tmp/qa11b-fp`.

## Files in this folder

| File | What it is |
|---|---|
| `QA_GUARD_INDEPENDENT_ROUND11B_2026-12-17.md` | This report |
| `qa11b-pytest.log` | Item 1 output |
| `qa11b-range.log` | Item 2 output |
| `h11b.py` | `h11.py` repointed to the 11b scratch repos, plus 10 cases (R11B-01…07, BN11B-01…03); 272 cases in total |
| `results_r11b.jsonl`, `run11b_driver.log` | 3L results |
| `diff11b.py`, `diff11b.jsonl`, `diff11b_[1-6].log`, `analyze11b.py`, `diff11b_analysis.log` | 4-version static differential |
| `runtime11b.py`, `runtime11b.log` | Runtime proofs |
| `fp_scan11b.py`, `fp_scan11b.log` | Whole-tree false-positive scan and upgrade path |

**This report does not claim that the guard is fully secure.**
