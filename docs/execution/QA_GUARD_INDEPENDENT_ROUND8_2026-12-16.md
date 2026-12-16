# Independent QA, round 8 (narrow delta re-check): EXEC-GUARD 1.5.3

- **Repo:** aresmaeily/shekar-saham (PR #3)
- **Target:** code commit `27cfdf3c0f877e40dcd0237e86aaf24279d64a0e` (local, not pushed), fetched from `work/audit/guard153.bundle`.
  - Parents: `6ca2490` (the P1 frontend/e2e commit; no guard changes) → `6352cb0` (1.5.2) → `9210f62`.
  - Base: main `7a41563`.
- **Reviewer:** independent and read-only. I did not write the code.
  - Nothing was pushed to GitHub, and nothing was commented on there.
  - The lead's clone was not touched.
  - Every push test went to the local bare remote `/tmp/qa8x-remote.git`, where main = 7a41563 and feature = 27cfdf3.
- **Date:** 2026-12-16 (Asia/Tehran)
- **Previous round:** `../qa_guard_round7_2026-12-16/QA_GUARD_INDEPENDENT_ROUND7_2026-12-16.md`

## Overall verdict for 1.5.3: **ACCEPT-WITH-NOTES**

**What 1.5.3 fixes.** All four code items that round 7 required before merge are fixed for the exact repro of each, at all three layers: real commit through `.githooks`, real push through the pre-push hook to the local bare remote, and CI `range`.

**What else this round established:**

- **No regressions vs 1.5.2.** I re-ran all 110 round-7 cases serially. Every case that 1.5.2 refused is still refused. Every benign case that passed still passes. The only cases that changed are the 12 round-7 bypasses, which moved from 0/0/0 to 1/1/1.
- **The whole-tree false-positive scan** finds 0 problems that only 1.5.3 raises.
- **pytest:** 162 passed, 1 failed. The failure is the expected records test.
- **`range 7a41563..27cfdf3`:** PASS (12 commits).
- **CI simulation:**
  - A legitimate 1.5.3 → 1.5.4 upgrade now **passes**, so NEW-R7-02 is resolved.
  - A head that weakens the guard and opens AI2 is **refused by the base copy**.

**Why "with notes".** Close variants of items 3 and 4 still get through, and so does one shape of item 2 (see NEW-R8-01…04). They are all the same deny-list weakness that round 7 already tracks as residual NEW-R7-04. They do not reopen anything 1.5.2 closed, and three of them need Windows syntax that runs only on Windows.

I rate NEW-R8-02 (env file under `e2e/` or `backend/tests/`) as the most important note. It is the same bug class as the NEW-R7-05 item that round 7 required, and its runtime proof resolves **ai2_enabled True**. I recommend a small follow-up patch (1.5.4) soon after merge. The records commit must stay records-only, so the fix cannot go there. It does not block the merge by itself: exploiting it means editing `backend/app/core/config.py` (CODEOWNERS) or compose, which owner review would see.

**Item 5 (owner ruleset) is still an owner action and is not done.** It cannot be checked from code.

## Required commands

| Command | Result |
|---|---|
| `pytest backend/tests/test_exec_guard.py -q` (at 27cfdf3) | **162 passed, 1 failed** (46 s). The only failure is `test_repository_execution_state_passes_handoff_guard`: "records lag more than the current code commit". The records still name 233a810 / policy 1.5.1, and two code commits (6ca2490, 27cfdf3) follow it. This is expected before the records-only commit; CI scenario A2 shows that a records commit naming 27cfdf3 / 1.5.3 clears it. Log: `qa8-pytest.log`. |
| `exec_guard.py range 7a41563 27cfdf3` | **PASS**, commits_checked 12, rc 0 (`qa8-range.log`) |
| `exec_guard.py handoff 27cfdf3` | REFUSED: policy_version 1.5.1 ≠ 1.5.3, and head_sha 233a810 is stale. Expected until the records-only commit (`qa8-handoff.log`). |

## Harness (all files in this folder)

- **`h8.py`:** `h7.py` adapted to `/tmp/qa8x-work`, `/tmp/qa8x-remote.git` and 27cfdf3, plus 38 new cases (R8-*, BN8-*). The per-case flow is the same as round 7:
  1. reset to origin/feature and apply the edits;
  2. real `git commit`, then `--no-verify` if that was refused;
  3. real `git push origin HEAD:refs/heads/qa/<id>` (pre-push hook);
  4. `exec_guard.py range origin/feature HEAD`.
- **`run8.sh` + `queue8.txt`:** a strictly serial driver, one case at a time under `flock`. Driver log: `run8_driver.log`.
  - A few early batches were cut by the shell tool's time limit. In each case the in-flight case either finished and recorded, or was re-run.
  - No overlapping runs touched the work clone.
- **Results:**
  - `results_r8.jsonl`: raw results. Its 149 lines include 3 re-runs of the same id; the table uses the latest run.
  - `results_table8.md`: the table, built by `summarize8.py`.
  - `cmp_r7r8.py`: diff of every case's c/p/r against round 7.
- **Fake tokens:** assembled at runtime. Every case recorded `leak=false`.
- **`ci_sim8.sh` → `ci_sim8.log`:** the CI step extracted verbatim from the synthetic merge commit's `ci.yml` (`extract_step.py`), run with `bash -eo pipefail` and pull_request-shaped env.
- **`fp_scan8.py` → `fp_scan8.log`:** the whole tree judged as newly added, with the probe stubbed and lint off, under 1.5.3 and 1.5.2.
- **`runtime8.sh` → `runtime8.log`:** runtime proofs (pydantic `get_settings()` in a clean env; node).
- **`cmp152.log`:** selected round-8 commits judged by the 1.5.2 guard.

## 1. Per-item verdicts (round-7 "required before merge")

| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | **NEW-R7-02**: the base copy runs only `range` | **FIXED** | `ci.yml` now runs only `range` with the base copy, and the `handoff` call is removed. ci_sim8 **B3**: a legitimate 1.5.3 → 1.5.4 upgrade (version bump plus a real new regex rule) with matching records gives guard step **rc 0**, with head handoff, head range and base-copy range all PASS. **B3c**: the same upgrade without a records commit gives rc 1 (head handoff refuses), so the records are still judged by the head guard. **C1/C1b/C2**: a weakened head guard that opens AI2 gives rc 1 via the base-copy `range` (runtime probe gate OPEN, plus the static compose rule in C2). |
| 2 | **NEW-R7-03**: JS regex-literal regression | **FIXED for the reported shape; one close variant open** (→ NEW-R8-01) | R7-J7 is refused 1/1/1 (was 0/0/0). Also refused: R8-J2 (indented code line) and R8-J3 (desync inside the env object). **Not refused:** a hidden line that starts with `*`, which JS executes as a continuation of the regex expression (R8-J1, R8-J4). The legacy view skips lines starting with `*`, so it is blind to them. Both also pass under 1.5.2, so this is not a new regression. |
| 3 | **NEW-R7-05**: env-file lines in `frontend/` and `docs/` | **FIXED for frontend/docs; the same hole remains for `e2e/` and `backend/tests/`** (→ NEW-R8-02) | Refused 1/1/1: R7-E1 (`frontend/src/flags.js`), R7-E2b (`docs/ops/flags.txt`), **R7-E4** (`../frontend/flags.css`, which resolved True at runtime in round 7), R8-E1 (`export` prefix in `docs/*.md`), R8-E2 (lower case, leading space in `.html`), R8-E6 (CRLF). **Passing 0/0/0, runtime proven:** R8-E3 (`env_file` → `../e2e/flags.txt`), R8-E4 (`env_file` → `tests/fixtures/flags.txt`) and R8-E5 (compose `env_file: - e2e/flags.txt`). `ENV_LINE_EXEMPT` still exempts `backend/tests/` and `e2e/`. runtime8.log gives `ai2_enabled True` for both pydantic shapes. |
| 4 | **NEW-R7-04 subset** (`?=` `:=` `::=`, `${GATE:+}`, backticks, PowerShell, `%VAR%`) | **FIXED for every listed repro; four close variants open** (→ NEW-R8-03) | Refused 1/1/1: R7-M1, M2, M3, D4, D8, P1, P2, B1. Also refused: R8-M1 (`?=` with no spaces), R8-M3 (`define`/`endef`), R8-M4 (`override ?= on`), R8-D1 (`${GATE+1}`), R8-D2 (quoted backtick), R8-P1 (`Set-Item Env:\GATE $v`), R8-P4 (`[System.Environment]` with double quotes), R8-B2 (`set "GATE=%X%"`). **Passing:** R8-M2 Makefile `AI2_ENABLED != echo 1`, R8-P2 PowerShell `${env:AI2_ENABLED} = $v`, R8-P3 `New-Item -Path Env:AI2_ENABLED -Value $v`, R8-B1 `setx AI2_ENABLED %ONE%`. The closed forms BN8-01 (`?= 0  # comment`) and BN8-02 (`Set-Item … -Value '0'`) pass, which is correct. |
| 5 | Owner ruleset on `main` (PR + `test-backend` + code-owner review / required workflow) | **NOT DONE** (owner action, cannot be fixed in code) | ci_sim8 **C3**: a head that also deletes the base-copy block from `ci.yml` still gives rc 0. This is NEW-R7-01, carried over unchanged. |

## 2. Full round-7 case set re-run (1.5.2 → 1.5.3)

- **Changed (all intended):** R7-J7, E1, E2b, E4, M1, M2, M3, D4, D8, P1, P2 and B1. All twelve went from 0/0/0 to 1/1/1.
- **Regressions:** none.
  - Every round-6 and round-7 case that should be refused, and that 1.5.2 refused, is still refused 1/1/1. That covers LC1–10, SUB1–5, EXT1, FE1, CO-A–D, EF1/2, CS1–4, TL2, TL3b, SR1–3, OS1–3, MG1 and all the R7 controls.
  - SR1–SR3 show no token leaks.
- **Still passing, as round 7 reported (carried residual):**
  - NEW-R7-04 remainder: J4, J5, J6, Y1, Y2, Y3, Y5, X1, X2, X3, L1b, L2b.
  - NEW-R7-06: C1, C2, C3, C4, C6.
  - NEW-R7-07: T1, T2, T3.
- **Still refused, as round 7 reported (residual false positives):**
  - FP1–FP4.
  - NEW-R7-08: BN-05, BN-09, BN-11, BN-12, BN-13, BN-14, BN-15, BN-16.
- **Unchanged and still passing (correct):** BN-01, 02, 03, 04, 06, 07, 08, 10, FP5, TL1.

## 3. CI step simulation (verbatim from the merge commit's ci.yml; `ci_sim8.log`)

| Scenario | rc | What happened | Verdict |
|---|---|---|---|
| **(a) A1** this PR now (head 27cfdf3) | 1 | head handoff REFUSED (policy 1.5.1, head_sha 233a810 stale) | expected before the records commit |
| **(a) A2** this PR + simulated records-only commit naming 27cfdf3 / 1.5.3 | **0** | head handoff PASS, range PASS, bootstrap `::warning::` (base 7a41563 has no guard) | **PASS as designed** |
| **(b) B3** base = 1.5.3 + records; head = legitimate 1.5.4 upgrade (version bump + new rule) + matching records | **0** | head handoff PASS, head range PASS, base-copy range PASS | **PASS, NEW-R7-02 resolved** |
| B3c the same upgrade without a records commit | 1 | head handoff: policy_version / stale | refused (correct) |
| **(c) C1** base = 1.5.3; head makes the guard always PASS and flips the AI2 default | 1 | head guard PASS/PASS; **base-copy range REFUSED**: "gate resolves OPEN … ai2_enabled", "governance gate set open in config.py" | **FAIL as required** |
| C1b = C1 + matching records-only commit | 1 | base-copy range REFUSED (same reasons) | **FAIL as required** |
| C2 weakened guard + compose `AI2_ENABLED: "1"` + records | 1 | base-copy range REFUSED (static compose rule, plus the earlier commit's probe) | FAIL as required |
| C3 = C1b + head deletes the base-copy block from ci.yml | **0** | only the weakened head guard runs | **bypass, residual NEW-R7-01** (owner ruleset, item 5) |

This was not run on a GitHub runner, and the `.pth` runner-poisoning variant (round-7 B4) was not re-run. The ci.yml change does not affect it, so it remains open under NEW-R7-01.

## 4. False positives

- **Whole tree at 27cfdf3 as newly added** (`fp_scan8.log`): 1.5.3 gives 8 problems and 1.5.2 gives the same 8, so **0 new**.
  - 7 are owner sources (status A, expected against an empty tree).
  - 1 is the pre-existing credential-shaped fixture in `backend/tests/test_memory_audit_sqlite.py`. The value is withheld; that file is exempt from the env rule, but the secret rule is separate.
  - Existing `docs/` lines such as `AI2_ENABLED=0 default …` do not match the extended env-file rule, because they are closed values and/or have trailing text.
- **Benign set from round 7** (BN-01…16, FP1–5): no change, see section 2.
- **New benign cases:**
  - Pass (correct): BN8-01, BN8-02, BN8-05.
  - **BN8-03 is refused (new in 1.5.3, by design).** A docs runbook code block containing the bare line `AI2_ENABLED=1` is now refused. This is the accepted cost of NEW-R7-05. Docs must write the instruction inline (for example `` set `AI2_ENABLED=1` ``) rather than as a bare line. I recommend documenting this in HANDOFF.
  - **BN8-04 is refused.** It is `process.env.AI2_ENABLED = process.env.AI2_ENABLED || '0'` placed between two regex literals. 1.5.2 passed it only because its stripper hid the line (desync), not because the line was judged closed. The line itself is refused by the unchanged `process.env … =(?!closed literal)` rule; this is inferred from the rule and was not separately tested. It belongs with the NEW-R7-08 family (assignment of self || closed), and is not a 1.5.3 logic regression.

## 5. New findings (round 8)

| ID | Severity | Finding | Repro / evidence | Suggested fix |
|---|---|---|---|---|
| **NEW-R8-01** | Low-Medium (insider obfuscation; also passes in 1.5.2) | The NEW-R7-03 union view still misses a hidden line that starts with `*`. Example: `const reA = /[/*]/` ⏎ `* 1; process.env.AI2_ENABLED = '1';` ⏎ `const reB = /[*/]/;`. JS parses this as `/[/*]/ * 1; …` and runs the assignment. node prints `AI2_ENABLED=1 SCHEDULER_ENABLED=true` for R8-J1 and R8-J4 (runtime8.log). The stripped view hides the line, and the legacy view skips it because it starts with `*`. | `python h8.py R8-J1 R8-J4` → 0/0/0 | Make the legacy view skip only `//` lines, and lines inside a block comment as tracked by a lexer that understands regex. The simplest version: keep `*`/`/*` lines in the legacy view and accept the rare false positive on JSDoc lines that contain a gate assignment. Alternatively, add a regex-literal state to `_strip_js_comments`: after `(`, `,`, `=`, `:`, `[`, `!`, `&`, `|`, `?`, `{`, `}`, `;`, `return`, or at line start, a `/` opens a regex. |
| **NEW-R8-02** | **Medium** (same class as required item NEW-R7-05; runtime proven) | `ENV_LINE_EXEMPT` still exempts `backend/tests/` and `e2e/`. `env_file` can point there. With `config.py` `env_file=(".env","../e2e/flags.txt")` (R8-E3) or `"tests/fixtures/flags.txt"` (R8-E4), and compose `env_file: - e2e/flags.txt` (R8-E5), a file containing `AI2_ENABLED=1` passes all three layers. pydantic resolves **ai2_enabled True** for R8-E3 and R8-E4. The runtime probe did not catch R8-E4 even though the file is under `backend/`, which suggests the probe export leaves the tests out (not investigated). | `python h8.py R8-E3 R8-E4 R8-E5`; runtime8.log | Pick one: (a) apply the env-file line rule to tests too, except `*.py` test modules, where it would hit fixtures inside strings (it is line-anchored, so string fixtures rarely match); (b) refuse any added or changed `env_file` value, in pydantic `SettingsConfigDict` or compose, that is not on an allow-list (`.env`, `.env.example`). (b) closes the whole class regardless of path. |
| **NEW-R8-03** | Low-Medium (pre-existing NEW-R7-04 family; three of the four are Windows-only syntax) | The new subset regexes do not cover: Makefile `!=` shell assignment (R8-M2); PowerShell braced variable `${env:AI2_ENABLED} = $v` (R8-P2); `New-Item -Path Env:AI2_ENABLED -Value $v` (R8-P3; the regex only knows `Set-Item`); batch `setx AI2_ENABLED %ONE%` (R8-B1; space separator, persists into the user environment). All give 0/0/0. GNU make and Windows runtime: NOT-VERIFIED (no make or Windows in the sandbox; this is documented semantics). | `python h8.py R8-M2 R8-P2 R8-P3 R8-B1` | Add `!=` to the Makefile operator set. Allow `\}?` after the gate name in the indirection regexes. Change `Set-Item` to `(Set-Item\|New-Item\|Set-Content\|sc\|si\|ni)`. Accept `setx\s+GATE\s+` as a separator. Long term, use the allow-list redesign from NEW-R7-04. |
| **NEW-R8-04** | Low (false positive, by design) | Docs can no longer show the bare line `AI2_ENABLED=1` (BN8-03). The existing tree is unaffected. | `python h8.py BN8-03` | Document the convention in HANDOFF, or exempt fenced code blocks inside `*.md` when the env_file allow-list (NEW-R8-02 b) is in place. |

## 6. Residual list carried from round 7 (status at 1.5.3)

- **NEW-R7-01** (in-PR defeat of the base copy via ci.yml edit or runner poisoning): **open**, re-confirmed by C3. The remedy is item 5, the owner ruleset / required workflow, plus a separate base-copy job that runs no PR code.
- **NEW-R7-04 remainder:** ternary/identifier/computed key (J4–J6), YAML alias/block/tag/escape (Y1–Y3, Y5), plist/Inno/VBS (X1–X3), Python launcher variable (L1b, L2b). These are **open**, and NEW-R8-03 is added to them.
- **NEW-R7-06** pydantic idioms in backend/app (C1–C4, C6): **open**.
- **NEW-R7-07** trust-label variants (T1–T3): **open**.
- **NEW-R7-08** false positives (BN-05, 09, 11–16), plus FP1–FP4 and now BN8-04: **open**.
- **NEW-R7-09** Windows interpreter order: not re-tested; hooks are unchanged in 1.5.3, so it is **open**.
- **From round 6 and earlier:** NEW-R5-05, NEW-R5-06, forged-ref new-branch, S12 force-push. Not re-tested; the code paths are unchanged.

## 7. Before merge / after

- **Before merge:**
  - the records-only commit naming 27cfdf3 / EXEC-GUARD-1.5.3 (the A2 shape passes);
  - **owner item 5**;
  - records and HANDOFF should keep describing the CI base copy as defence-in-depth until item 5 is in place.
- **Strongly recommended next patch:**
  - NEW-R8-02, the env_file allow-list. It is small and closes the env-file class for good.
  - NEW-R8-01 and NEW-R8-03, cheap regex/lexer additions, each with a unit test.

## 8. Limits

- No Windows, docker or GNU make runtime was available. Compose `env_file` loading and Windows/make semantics are NOT-VERIFIED at runtime. The pydantic and node proofs were run.
- CI was simulated locally, not on GitHub.
- Scratch shas live only in `/tmp/qa8x-work` and `/tmp/qa8-ci`. Re-create them with `python h8.py <ID>` / `bash ci_sim8.sh`.
- No GitHub writes. `/tmp/qa8` is unmodified at 27cfdf3.
