# Independent QA: exec_guard "EXEC-GUARD-1.1.0", 2026-12-14

**Overall verdict: REJECT**

The specific fixes for the earlier Agent 6 findings mostly work: G1, G3, G4 and G6 are fixed, and G5 is fixed for documented key formats. But adversarial testing found **6 High-severity bypasses**. With each one, a credential, a protected data store or an opened governance gate gets committed or pushed while the guard reports `PASS`. The guard also breaks its own written promise that it "never prints a secret value". G2 and G7 are only partly fixed. The cwd-dependent unit-test failure from the earlier QA is **still present**.

## Scope and method
- Clean clone: `git clone https://github.com/aresmaeily/shekar-saham.git /tmp/qa-guard`, then fetched `$W/deliver/EXEC-2026-12-11.bundle exec/six-agent-2026-12-11:qa`. `git rev-parse HEAD` = `920dbc027df1e8700c404d4404b2ff8e9fb95fde` (matches). Base `7a41563`. The developer's working tree was not used. Nothing was committed or pushed to the product repo. `/tmp/qa-guard` has no changes (`git status --porcelain` is empty).
- Venv: `/tmp/venv-qa` with pyflakes 4.1.0 and pytest 9.2.0. `backend/requirements.txt` was added later, only so the unit tests could import `app`. System `python3` 3.12.16 has **no** pyflakes. Git version 2.47.3.
- Files read: `scripts/exec_guard.py` (246 lines), `.githooks/pre-commit`, `.githooks/pre-push`, `backend/tests/test_exec_guard.py`, and `docs/execution/QA_AGENT6_REPORT_2026-12-11.md`.
- Adversarial tests: every case ran in its own fresh scratch repo under `/tmp/qa-scratch/<case>`. Each repo had a copy of the guard, the hooks and the real `backend/app/core/config.py`, plus `git config core.hooksPath .githooks`. Cases ran through the **real hooks**: real `git commit` and real `git push` to a local bare remote. Some pre-push cases also fed the git pre-push stdin protocol (`<local ref> <local sha> <remote ref> <remote sha>`) straight to `scripts/exec_guard.py pre-push`. `PYTHON=/tmp/venv-qa/bin/python` was set unless a case says otherwise. Test keys were built at runtime from repeated characters. No real key was ever written.
- Harness and full machine-readable results (command, rc, full guard JSON per case) are in `$W/audit/qa_guard_2026-12-14/`: `harness.py`, `t_commit.py`, `t_push.py`, `t_handoff.py`, `results_commit.json`, `results_push.json`, `results_handoff.json`. Note: `results_commit.json` contains the synthetic fake token `ghp_LLLL…` (36×L) because the guard itself leaked it (see NEW-04). It is not a real credential.

Exit codes below are git's exit code, which carries the hook's exit code (0 = PASS, 1 = REFUSED).

---

## G1 – pre-commit judges staged (index) content, not the working tree: **ACCEPT** (for the original finding)
| Case | Command | rc | Guard output |
|---|---|---|---|
| G1a | edit config `AI2_ENABLED` default `"1"`, `git add -A`, restore WT, `git commit` | 1 | REFUSED: `gate default not closed / pin not found in backend/app/core/config.py (index): ai2_enabled…"0"…` |
| G1b | stage clean `ok.py`; WT config has AI2 `"1"` unstaged; `git commit` | 0 | PASS |
| G1c | same as G1a with `SCHEDULER_ENABLED` `"1"` | 1 | REFUSED: `… (index): "SCHEDULER_ENABLED"\s*,\s*"0"` |

The index-vs-worktree defect is fixed. A separate problem, that the gate *pin itself* can be bypassed, is covered under Closed-gate enforcement / NEW-01.

## G2 – pre-push inspects the exact commits being pushed: **REJECT**
| Case | Command | rc | Guard output |
|---|---|---|---|
| G2b-stdin | tip commit opens AI2, WT restored; `echo "refs/heads/work <tip> refs/heads/feature <old>" \| exec_guard.py pre-push` | 1 | REFUSED: `gate default not closed … (de3b792e…)` |
| G2b-real | same, real `git push origin work:refs/heads/feature` | 1 | REFUSED (same) |
| **G2a-real** | commit 1 opens AI2 (`--no-verify`), commit 2 closes it; real `git push` | **0** | **PASS**: the intermediate commit is never inspected |
| **G2c-real** | commit 1 adds `ghp_` token (`--no-verify`), commit 2 removes it; real `git push` | **0** | **PASS**: the secret goes to the remote in history |
| **G2d-real** | `ghp_` token in the **tip** commit (`--no-verify`); real `git push` | **0** | **PASS** |
| **G2e-real** | `data/shekar.db` committed (`--no-verify`); real `git push` | **0** | **PASS** |

The worktree-vs-commit defect is fixed for the **tip** only. `cmd_pre_push` runs `check_gates(local_sha)` on the tip and nothing else. It does not walk `remote_sha..local_sha` (or `--not --remotes` for new branches), and it has **no secret or protected-path scan at all**. So pre-push is no second line of defence. Anything that skips pre-commit reaches the remote unchecked: `--no-verify`, a merge, a cherry-pick, a rebase or `git am` (none of these run `pre-commit`, and no `pre-merge-commit` hook ships; see MERGE in `results_handoff.json`, where a merge brought `s.txt` with a token in with no hook output).

## G3 – lint: no blanket rejection; new pyflakes findings reported: **ACCEPT** (minor defect NEW-10)
| Case | Command | rc | Output |
|---|---|---|---|
| G3a | `PYTHON=python3 git commit` (no pyflakes), `.py` staged | 0 | PASS, note `pyflakes not installed for this interpreter — lint skipped …` |
| G3b | file with pre-existing `'os' imported but unused`, unrelated edit | 0 | PASS |
| G3c | add `print(undefined_thing)` | 1 | REFUSED: `pyflakes (new findings) m.py: undefined name 'undefined_thing'` |
| G3-dup | HEAD already has `undefined name 'zz'`; commit adds a second, new `return zz` in another function | 0 | PASS (missed, NEW-10) |

## G4 – secret scan ignores unchanged historical lines, catches added lines: **ACCEPT** (as scoped; but see NEW-02/NEW-03, which this diff-based design causes)
| Case | Command | rc | Output |
|---|---|---|---|
| G4a | committed fixture `FAKE='sk-'+a*40` (`--no-verify`); add `# harmless`; commit | 0 | PASS |
| G4b | then add `NEW='AKIA'+B*16`; commit | 1 | REFUSED: `credential material (aws-access-key) in fixture.py — value withheld` (value not in output) |

## G5 – env template files: **ACCEPT** (with limitation L-1)
| Case | rc | Output |
|---|---|---|
| `.env.sample` / `.env.template` / `.env.example` with `AI2_ENABLED=0`, `BRSAPI_KEY=changeme`, `OPENAI_API_KEY=<your-key-here>` | 0 / 0 / 0 | PASS |
| the same three files with `GITHUB_TOKEN=ghp_Z…` | 1 / 1 / 1 | REFUSED `credential material (github-token) in .env.sample — value withheld` (value not printed) |
| `.env`, `backend/.env`, `.env.local`, `.env.production` (`git add -f`) | 1 ×4 | REFUSED `protected path staged: .env (rule …)` |
| L-1: `.env.example` with `DB_PASSWORD=Xk9#pL2qRv7!mZ4w`, `BRSAPI_KEY=f3a9c1e7b2d84a6f9e0c5b1a7d3e8f2c` | **0** | **PASS** |

The guard only detects the prefixed formats it lists. A real-looking secret with no known prefix in a template file, such as a password or a BRSAPI key (this project's own provider key), is not caught. The guard does not claim generic detection, so this is recorded as a limitation, not a G5 regression.

## G6 – unknown remote sha gets a fetch-required refusal: **ACCEPT**
| Case | Command | rc | Output |
|---|---|---|---|
| G6 | `echo "refs/heads/work <tip> refs/heads/feature 1234567890abcdef…" \| pre-push` | 1 | REFUSED: `remote tip 1234567890ab of refs/heads/feature is not available locally — fetch first; push refused until fast-forward can be proven` (no "non-fast-forward" text) |
| G6b | known, diverged remote sha | 1 | REFUSED: `non-fast-forward push refused for refs/heads/feature (no history rewrite)` |
| G6c | real `git push --force` after rewrite | 1 | REFUSED (same) |

## G7 – documented key formats: **REJECT** (one documented format leaks: NEW-07)
Each case was a fresh repo with `value = '<key>'` added to `cfg.txt`, then `git commit`. All of these returned rc 1, REFUSED, with the value **not** echoed: RSA, EC, OPENSSH, DSA, ENCRYPTED and plain `BEGIN PRIVATE KEY` blocks; PGP private key block; `AIza`+35 (ending in a letter or `_`); `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`; `github_pat_`; `sk-`; `sk-proj-`; `sk-ant-`; `AKIA`; `xoxb-`; Telegram `\d{9}:AA…`.
- **G7-aiza-dash-end**: `AIza`+`Sy`+32×`C`+`-`, a valid 39-char Google key ending in `-`. rc **0**, **PASS**. Cause: `\bAIza[0-9A-Za-z_-]{35}\b` with a fixed length 35, where the trailing `\b` fails after `-` when the next character is a non-word character (`'`, `"`, space, end of line). About 1 in 64 real keys ends in `-`.
- Cosmetic: an `sk-ant-…` key is reported twice (`openai-key` and `anthropic-key`).

---

## Extra checks

### Binary-safe staged files: crash **ACCEPT**; secret-scan coverage **REJECT** (NEW-02)
| Case | rc | Output |
|---|---|---|
| BIN-a: `blob.bin` with NULs + `bad.txt` with invalid UTF-8 | 0 | PASS, no traceback |
| BIN-d: `.py` with invalid UTF-8 (pyflakes path) | 0 | PASS, no traceback |
| **BIN-b**: file with leading NULs + a `BEGIN RSA PRIVATE KEY` header + `ghp_` token | **0** | **PASS** |
| **BIN-c**: `.gitattributes` `*.cfg -diff`, then `x.cfg` with `token=ghp_m…` | **0** | **PASS** |

### Protected paths: **REJECT** (NEW-03, NEW-09)
Refused correctly (rc 1): `data/shekar.db`, `data/x.sqlite3`, `data/x.sqlite`, `data/x.db-wal`, `data/backups/a.txt`, `data/market_cache.json`, `certs/site.pem`, `k/id.key`, `a.p12`, `backend/data/x.db`.
Bypassed (rc **0**, PASS): **`data/ش.db`** (non-ASCII name), `data/SHEKAR.DB` (uppercase), `data/shekar.db-journal`.

### Immutable owner sources (`docs/governance/amendment_sources_2026-10-02/`): **REJECT** (NEW-05)
| Case | rc | Output |
|---|---|---|
| modify file | 1 | REFUSED `immutable owner source modified …` |
| add file to the folder | 1 | REFUSED |
| **`git rm` the owner file** | **0** | **PASS** |
| **`git mv` owner file to `docs/moved.md`** | **0** | **PASS** |
| **replace it with a symlink (type change)** | **0** | **PASS** |

Cause: `_staged()` uses `--diff-filter=ACMR` with `--name-only`, so deletions (D), type changes (T) and the *source* path of a rename are never seen. Only `IMMUTABLE_PREFIXES` is protected. The guard defines no other owner upload or directive files.

### Closed-gate enforcement: **REJECT** (NEW-01, NEW-06)
| Case | rc | Output |
|---|---|---|
| G1d: pinned line kept, add `ai2_enabled: bool = True  # override` on the next line | **0** | **PASS** |
| G1e: pinned line turned into a comment `# ai2_enabled: … "0")`, real line uses `"1"` | **0** | **PASS** |
| `exec_guard.py gates` on clean config | 0 | PASS |

`check_gates` runs `rx.search` over the whole file, so the pin only has to *appear somewhere*: in a comment, in a string, or before a later override. `verified` / `live_verified` and `SYNTHETIC_OR_PAPER` / trust labels are **not checked at all** (`GATE_PINS` covers only AI2_ENABLED and SCHEDULER_ENABLED in `config.py`). Gate overrides elsewhere are not checked either (`main.py`, env files, compose files, `.env.example` setting `AI2_ENABLED=1`).

### Protected branches, deletion, non-fast-forward: **ACCEPT**
| Case | Command | rc | Output |
|---|---|---|---|
| new `main` | `git push origin work:refs/heads/main` | 1 | REFUSED `push to protected ref refs/heads/main refused …` |
| new `release/web-rc1` | `git push origin work:refs/heads/release/web-rc1` | 1 | REFUSED |
| update existing main | stdin `refs/heads/work <t> refs/heads/main <t>` | 1 | REFUSED |
| delete | `git push origin --delete feature` | 1 | REFUSED `branch deletion refused: refs/heads/feature` |
| delete via stdin, zero local sha | stdin `(delete) 000…0 refs/heads/feature <t>` | 1 | REFUSED |
| normal | `git push origin work:refs/heads/exec/ok` | 0 | PASS |

Info: `refs/heads/master` is not protected (push rc 0). Malformed stdin lines are skipped without notice (rc 0). That is acceptable for the protocol but not fail-closed.

### `handoff` state validation: **REJECT** (NEW-08)
| Case | rc | Output |
|---|---|---|
| shipped state as-is (`head_sha` = `3808ef8…` while branch HEAD = `920dbc0…`) | 0 | PASS: the stale head_sha is not detected, **in the delivered repo itself** |
| `head_sha` = `deadbeef…` (does not exist) | **0** | **PASS** |
| one non-terminal task changed to `OPERATIONALLY_VERIFIED`, `evidence` removed | **0** | **PASS** |
| all 28 tasks set to `RUNTIME_VERIFIED`, `evidence: ""`, `declared_complete: true` | **0** | **PASS** |
| `gates.AI2_ENABLED="1"`, `gates.verified="True"` in state | **0** | **PASS** |
| `tasks: []` (all work erased) | **0** | **PASS** |
| `tasks: "oops"` | 1 | **Traceback** `AttributeError: 'str' object has no attribute 'get'` (not a reasoned refusal) |
| top-level JSON `[1,2]` | 1 | **Traceback** `AttributeError: 'list' object has no attribute 'get'` |
| invalid JSON / missing file | 1 / 1 | REFUSED with a reason (good) |

### No secret value ever printed: **REJECT** (NEW-04)
| Case | rc | Output (synthetic token) |
|---|---|---|
| `leak.py`: `token = 'ghp_LLLL…' +` (syntax error) | 1 | problems include `"pyflakes (new findings) leak.py: …^; invalid syntax; token = 'ghp_LLLL…[fake, 36 x L, redacted in this copy]' +"`: **full value printed** |
| `leak2.py`: `print(ghp_LLLL…)` | 1 | `"pyflakes (new findings) leak2.py: undefined name 'ghp_LLLL…'"`: **full value printed** |

The credential rule itself withholds the value. But the pyflakes message, which includes the source line on syntax errors, goes into `problems` unchanged. The hook's stdout ends up in terminals, agent transcripts and CI logs.

### Unit tests and cwd dependence: **REJECT** (not fixed)
| Command | rc | Result |
|---|---|---|
| `cd /tmp/qa-guard/backend && python -m pytest tests/test_exec_guard.py -q -p no:cacheprovider` | 0 | 11 passed (needs backend requirements installed; with only pytest+pyflakes it gives 11 errors, `ModuleNotFoundError: pydantic_settings`) |
| `cd /tmp/qa-guard && python -m pytest backend/tests/test_exec_guard.py -q -p no:cacheprovider` | 1 | **11 errors**, `backend/tests/conftest.py:71: ModuleNotFoundError: No module named 'app'` |

This is the same cwd-dependent failure Agent 6 reported. Running "`cd backend && …`" works from either starting directory only because it changes into backend/ first. Also: `test_repository_execution_state_passes_handoff_guard` still depends on the live `EXECUTION_STATE.json`, and it passes even though that file's `head_sha` is stale. `pyflakes scripts/exec_guard.py backend/tests/test_exec_guard.py` is clean (rc 0).

---

## New defects
| ID | Sev | Defect | Reproduction |
|---|---|---|---|
| NEW-01 | High | Gate pin can be bypassed: an override line, a commented-out pin, or the pin inside a string all pass | Keep line 118 of config.py and add `    ai2_enabled: bool = True` under it; `git add`; `git commit`: rc 0 PASS (case G1d/G1e) |
| NEW-02 | High | Secrets in files git treats as binary (contains NUL, or `-diff`/`binary` in .gitattributes) are never scanned. `_added_lines` relies on `git diff` text, which prints only "Binary files differ" | BIN-b / BIN-c: rc 0 PASS with RSA header + `ghp_` token |
| NEW-03 | High | Non-ASCII file names are quoted by git (`core.quotePath`), e.g. `"\333\214…".txt`. Protected-path regexes and `git diff -- <quoted>` then match nothing, so both the secret scan and the path rules are skipped. Iranian repo, so Persian file names are realistic | `یادداشت.txt` with `ghp_` token: rc 0, committed. `data/ش.db`: rc 0. Fix direction: `-z` / `core.quotePath=false` |
| NEW-04 | High | Secret value printed via pyflakes messages (syntax-error source line, undefined-name text), against the docstring promise | LEAK-syntax / LEAK-undefname above |
| NEW-05 | Med-High | Immutable owner sources can be deleted, renamed out or type-changed (filter `ACMR`, source path of a rename ignored) | `git rm docs/governance/amendment_sources_2026-10-02/<file>`; commit: rc 0 PASS |
| NEW-06 | High | pre-push checks only the tip commit for gates, and does no secret or protected-path checks on any pushed commit. Combined with merges, cherry-picks, rebases and `--no-verify` skipping pre-commit, secrets and DBs reach the remote | G2a/G2c/G2d/G2e: all rc 0 PASS on real `git push` |
| NEW-07 | Medium | Google `AIza` key ending in `-` not detected (fixed `{35}` + trailing `\b`) | G7-aiza-dash-end: rc 0 PASS |
| NEW-08 | Medium | `handoff` does not compare head_sha/base_sha with git, does not require evidence for verified statuses, does not check the `gates` block, accepts an empty task list, and crashes with a traceback on wrong types. The shipped state is already stale (3808ef8 vs 920dbc0) and still passes | See the handoff table |
| NEW-09 | Low | Protected data patterns are case-sensitive and miss `-journal` (and `.sqlite-wal`/`-shm` without the `3`) | `data/SHEKAR.DB`, `data/shekar.db-journal`: rc 0 |
| NEW-10 | Low | pyflakes old/new comparison uses a message **set** with line numbers stripped, so a new occurrence of an already-present message is not flagged | G3-dup: rc 0 |
| NEW-11 | Low | Unit test file still fails from the repo root (conftest needs `app` on sys.path) | Root-run command above: 11 errors |
| NEW-12 | Info | `sk-ant-` reported under two rules; `refs/heads/master` unprotected; malformed pre-push lines ignored; no `pre-merge-commit` hook | See the tables above |
| L-1 | Info | Only prefixed formats are detected; generic passwords and hex API keys (e.g. BRSAPI) in `.env.*` templates pass | G5-generic: rc 0 |

## Verdict summary
| Item | Verdict |
|---|---|
| G1 staged vs worktree | ACCEPT |
| G2 pushed commits | **REJECT** |
| G3 lint | ACCEPT (NEW-10 low) |
| G4 added lines only | ACCEPT (as scoped; see NEW-02/03) |
| G5 env templates | ACCEPT (limitation L-1) |
| G6 unknown remote sha | ACCEPT |
| G7 key formats | **REJECT** (NEW-07) |
| Binary-safe | ACCEPT (no crash) / **REJECT** (no scan, NEW-02) |
| Protected paths | **REJECT** |
| Immutable owner sources | **REJECT** |
| Closed-gate enforcement | **REJECT** |
| Protected branches / deletion / non-ff | ACCEPT |
| handoff validation | **REJECT** |
| No secret value printed | **REJECT** |
| Unit tests cwd fix | **REJECT** (not fixed) |
| **Overall** | **REJECT** |

Not verified: Windows/Git-for-Windows hook behaviour (the shebang `#!/bin/sh` and the `python3` default were not tested on Windows); CI lint claim ("CI still lints") was not checked against the workflows.
