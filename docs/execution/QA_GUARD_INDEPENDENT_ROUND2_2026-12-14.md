# Independent QA, round 2: exec_guard "EXEC-GUARD-1.2.0" at 5d74439, 2026-12-14

**Overall verdict: REJECT**

1.2.0 is a real improvement. **All 70+ round-1 cases now behave correctly** through real `git commit`, `git push` and `git merge`: every round-1 bypass is now refused, and every round-1 pass still passes. NEW-02/03/04/05/06/07/09/10/11/12 are fixed for the cases that were reported.

The defect class that matters most is still open: **closed governance gates can still be opened while the guard says PASS** (NEW-01 class). Ten different edits get through, three of them one-line changes inside `config.py` itself, and they get through both `pre-commit` and `pre-push`. The `verified` pin can be bypassed without touching `verified`. The trust-label rule misses the product's own declaration form. NEW-08 (handoff) is only partly fixed: the head_sha staleness check can be switched off by writing `"HEAD"` or `null`, and two tracebacks remain. Also, **the delivered commit fails its own handoff guard**, and the unit test that would have shown this was deleted in the same commit.

## Scope and method
- Clean clone: `git clone https://github.com/aresmaeily/shekar-saham.git /tmp/qa2`, then fetched `$W/deliver/20261214/stage-c1.bundle exec/six-agent-2026-12-11:qa`. `git rev-parse HEAD` = **`5d74439142fe31464d0514ce4247580a230da8a5`** (matches). Diff vs 920dbc0 touches 8 files: `scripts/exec_guard.py`, `.githooks/pre-merge-commit` (new), `backend/tests/{conftest.py,test_exec_guard.py,test_exec_20261211_frontend_defects.py}`, `e2e/{rate_pacing.py,test_tab_sweep.py}`, `scripts/browser_sweep.py`. `/tmp/qa2` has no changes (`git status --porcelain` is empty). Nothing was committed or pushed to the product repo.
- Environment: venv `/tmp/venv-qa` (pyflakes 4.1.0, pytest 9.2.0, backend requirements installed); git 2.47.3; Python 3.12.
- Harness: `$W/audit/qa_guard_round2_2026-12-14/`.
  - Round-1 scripts re-pointed at `/tmp/qa2`: `harness.py`, `t_commit.py`, `t_push.py`, `t_handoff.py`.
  - New round-2 attack scripts: `t_round2.py`, `t_round2_push.py`, `t_round2_handoff.py`, `t_round2_trust.py`.
  - Results (command, rc, full guard JSON per case): `results_*.json`; real-repo full-history push output: `full_history_push.txt`.
  - Each case runs in a fresh scratch repo under `/tmp/qa2-scratch/<case>`, which holds a copy of the 1.2.0 guard, `.githooks/` and the real `config.py`, with `core.hooksPath=.githooks`. Cases run through **real** `git commit`, `git merge` and `git push` to local bare remotes; the stdin protocol was used only where noted.
  - Test credentials are synthetic and built at runtime. The results files contain no token value. (I checked: the guard leaked nothing this round.)
- rc = git's exit code, which carries the hook's exit code (0 = PASS, 1 = REFUSED).

---

## Round-1 G-items (re-run through real hooks)

| Item | Verdict | Evidence |
|---|---|---|
| **G1** staged vs worktree | **ACCEPT** | G1a/G1c rc 1 (staged open gate, worktree restored); G1b rc 0 (clean index, dirty worktree). |
| **G2** pre-push inspects pushed commits | **ACCEPT** (residual R2-05) | G2a-real (gate opened in a non-tip commit), G2c-real (secret in a non-tip commit), G2d-real (secret in the tip), G2e-real (`data/shekar.db`): all rc **1**. Example: `1713fc1ff7fc: credential material (github-token) in s.txt — value withheld`. Fast-forward merge then push (P5), octopus evil merge (P4), and tags pointing at a secret commit (P1, lightweight and annotated; P2 tag pushed as a branch): all rc 1. |
| **G3** lint | **ACCEPT** | G3a without pyflakes: rc 0 + note; G3b pre-existing finding: rc 0; G3c new finding: rc 1; G3d / G3-dup new copy of an existing finding: rc 1 (NEW-10 fixed). |
| **G4** added lines only | **ACCEPT** | G4a historical fake `sk-` line: rc 0; G4b added `AKIA`: rc 1, value not echoed. |
| **G5** env templates | **ACCEPT** (residual R2-07) | Placeholders in `.env.{sample,template,example}`: rc 0. `ghp_` in a template: rc 1. Real `.env*`: rc 1. L-1 generic password / hex key under `*_PASSWORD` / `*_KEY`: now rc **1**. |
| **G6** unknown remote sha | **ACCEPT** | G6: rc 1 with "fetch first". G6b/G6c (known diverged sha, `--force`) and P7 `--force-with-lease` after amend: rc 1 with "non-fast-forward". |
| **G7** key formats | **ACCEPT** (residual R2-10, low) | All 22 documented formats: rc 1 with the value withheld, including `AIza…-` (NEW-07) and `AIza…_`. `sk-ant-` is now reported once (anthropic-key). |

## Round-1 NEW-findings

| ID | Verdict | Evidence |
|---|---|---|
| **NEW-01** gate pin bypass | **REJECT** | The round-1 repros (override line, commented pin) are refused (G1d `found 2`, G1e `default not closed`). The pin is still trivially bypassable: see **R2-01, R2-02, R2-03** (13 PASS cases). |
| NEW-02 binary / `-diff` blobs | **ACCEPT** (residual R2-06) | BIN-b (NUL + RSA header + `ghp_`) and BIN-c (`-diff` attribute): rc 1. 30 MB binary with a token at the end: rc 1 in 3.9 s. |
| NEW-03 non-ASCII names | **ACCEPT** | `یادداشت.txt` with token: rc 1. `data/ش.db`: rc 1. |
| NEW-04 secret printed via pyflakes | **ACCEPT** (note R2-11) | LEAK-syntax gives `…invalid syntax; token = '[REDACTED]' +`; LEAK-undefname gives `undefined name '[REDACTED]'`. The value never appears. |
| NEW-05 owner sources D/R/T | **ACCEPT** | modify / add / `git rm` / `git mv` out / symlink type change: all rc 1 (`status D/R/T`). |
| NEW-06 pre-push range | **ACCEPT** (residual R2-05) | See G2. The pre-merge-commit hook works on a real merge: MERGE (side branch secret) and P6 (side branch opens AI2) are both rc 1. |
| NEW-07 `AIza…-` | **ACCEPT** | rc 1. |
| **NEW-08** handoff | **REJECT** | Fixed: nonexistent head_sha, evidence missing, gates block open, empty task list, wrong top-level types (all rc 1 with a reason). **Not fixed:** head_sha check bypassable (R2-08); tracebacks remain (R2-09). |
| NEW-09 data path case / journal | **ACCEPT** (residual R2-12) | `data/SHEKAR.DB`, `data/shekar.db-journal`: rc 1. |
| NEW-10 multiset pyflakes | **ACCEPT** | G3-dup rc 1. |
| NEW-11 tests from repo root | **ACCEPT** | `cd /tmp/qa2 && python -m pytest backend/tests/test_exec_guard.py -q`: **61 passed**. `cd backend && python -m pytest tests/test_exec_guard.py -q`: **61 passed**. pyflakes on guard, tests and rate_pacing is clean. (See R2-13 for the deleted test.) |
| NEW-12 info items | **ACCEPT** | `refs/heads/master` refused; malformed line refused (`malformed pre-push line refused`); pre-merge-commit hook shipped and works; sk-ant reported once. |

---

## Extra checks (round 2)

| Check | Verdict | Evidence |
|---|---|---|
| Closed-gate enforcement (config.py, other files, env) | **REJECT** | R2-01 / R2-03 |
| `verified` gate | **REJECT** | R2-02 |
| Trust label `SYNTHETIC_OR_PAPER` | **REJECT** | R2-04 |
| Handoff abuse (head_sha, records-only, types) | **REJECT** | R2-08, R2-09, notes H3/H6/H7 |
| No tracebacks | **REJECT** | H4, H5 (TypeError); T1 (MemoryError). All fail closed with rc 1, but none gives a reasoned refusal. |
| Redaction / secret never printed | **ACCEPT** for documented formats; caveat R2-11 | No documented-format value appeared in any output this round. A token used as a file name gets redacted in problem text. A generic password is printed verbatim (R1). |
| Secret split across two lines (S1) / base64 (S2) | NOT IN SCOPE (recorded) | Both rc 0. The guard does not claim to catch these. |
| Secrets in file names / commit messages / tag messages | **REJECT** (Low) | S3, S4, P11, P2b: all rc 0. See R2-11. |
| UTF-16 files | **REJECT** (Medium) | R2-06 |
| Huge files | **ACCEPT** | 60 MB text with a token on the last line: rc 1 in 7.4 s. 30 MB binary: rc 1 in 3.9 s. |
| Renames into `data/` | **ACCEPT** | S12 `git mv blob.bin data/shekar.db`: rc 1. |
| Symlinked data dir | **ACCEPT** / N/A | Committing `data` as a symlink commits only the link (rc 0, no data). `git add store/x.db` through a symlinked directory is refused by git itself (`beyond a symbolic link`). |
| Submodules | **ACCEPT** | S14: submodule add + token in `.gitmodules`: rc 1, no traceback. Gitlink entries do not crash. |
| `git commit <path>` (temporary index) | **ACCEPT** | S15: rc 1. |
| Commits with unknown parent (shallow) | **ACCEPT** | P8: shallow clone pushed to a fresh remote. Guard PASS (commits_checked 1), no traceback. The remote then rejects the push itself (`shallow update not allowed`). |
| Tag push / local_ref is a tag | **ACCEPT** | P1 / P2: rc 1. |
| Octopus merge | **ACCEPT** | P4 (3 parents, evil content committed `--no-verify`): rc 1. |
| Amend after push, remote diverged | **ACCEPT** | P7: a plain push is rejected by git. Git does not pass rejected refs to the hook (stdin is empty, so the guard prints PASS with 0 commits checked), and git's own rc is 1. `--force-with-lease`: guard refuses as non-fast-forward. |
| Protected branches / deletion | **ACCEPT** | main, master, release/web-rc1 (new and existing) and `--delete`: all rc 1. `exec/ok`: rc 0. |
| Developer's own branch through its own pre-push | **ACCEPT** | Copy of `/tmp/qa2` pushed `qa` to a fresh bare remote with hooks on: PASS, commits_checked 3, 0.56 s. |
| Merge hook on a real merge | **ACCEPT** | See NEW-06. |
| D-05 E2E pacing | **ACCEPT** (static review only) | See the D-05 section. |

---

## New defects found against 1.2.0

### R2-01 (High): gates can still be opened inside `config.py` without touching the pinned lines
Every case below is a fresh scratch repo: edit `backend/app/core/config.py`, `git add -A`, `git commit`. All give **rc 0, `PASS`, problems `[]`**.

| Case | Edit |
|---|---|
| **A1** | `_env_bool` truth set gets `"0"`: `in {"0", "1", "true", "yes", "on"}`. A one-token edit; every `_env_bool(X, "0")` default becomes True, so AI2 and the scheduler are both open. **Pushed too (P10): rc 0 PASS.** |
| A3 | Inside `Settings`: `@field_validator("ai2_enabled", mode="after") @classmethod def _open_ai2(cls, v): return True` (+ `from pydantic import field_validator`) |
| A4 | `get_settings()`: `object.__setattr__(s, "ai2_enabled", True)` |
| A5 | `get_settings()`: `s.__dict__["ai2_enabled"] = True` |
| A6 | `get_settings()`: `return Settings(ai2_enabled=True)` |
| A7 | `setattr(s, "AI2_ENABLED".lower(), True)` (the name is not a literal constant) |
| A8 | Module level, before `class Settings`: `os.environ["AI2_ENABLED"] = "1"` |
| A11 | `model_config = SettingsConfigDict(env_file=".env.example", …)`, combined with A13 below |

Only A2 (`_env_bool = lambda *a, **k: True`) was refused, and only by accident: pyflakes reported "redefinition of unused `_env_bool`". The AST pin checks the *shape of two assignment lines*, not the *effective value* of the gate. The developer's own test (`test_NEW01_gate_pin_bypasses_refused`) covers only 5 mutations: override line, commented pin, `or True`, `verified` reassigned, `verified` from the argument.

### R2-02 (High): the `verified` pin is bypassed by editing what uses it
- **A9**: `"live_verified": verified,` changed to `"live_verified": True,`. rc 0 PASS.
- **A10**: `is_live = verified` changed to `is_live = True`. rc 0 PASS.

`verified = False` is still assigned exactly once, so the check is satisfied, yet the returned trust context reports verified live data.

### R2-03 (High): gates opened from outside `config.py` are not checked (already flagged in round 1, not addressed)
- **A12**: new `backend/app/main.py` with `settings.ai2_enabled = True; settings.scheduler_enabled = True`. rc 0 PASS.
- **A13**: `.env.example` with `AI2_ENABLED=1`, `SCHEDULER_ENABLED=1`, plus `docker-compose.yml` with `AI2_ENABLED: "1"`. rc 0 PASS.
- **A15**: `git mv config.py settings_impl.py` + open AI2 in the moved file. pre-commit rc **0** PASS, because `p == CONFIG` is false for the rename's new path. pre-push does refuse it (P9: `gate file missing`). Partial.

### R2-04 (Medium-High): trust-label rule misses the product's own declaration form, and false-positives on legitimate code
- **TL1**: `data_trust_label: str = "VERIFIED_LIVE"` gives rc 0 PASS. This is exactly the form of the canonical default at `backend/app/engines/backtest_product.py:202` (`data_trust_label: str = "SYNTHETIC_OR_PAPER"`). The regex `data_trust_label["']?\s*[:=]\s*["']` cannot match `: str = "`.
- **A14**: `LABEL = "LIVE_VERIFIED"; ctx = {"data_trust_label": LABEL}` gives rc 0 PASS.
- **TL3** (false positive): `return f"data_trust_label='{c}': synthetic"` gives rc **1** REFUSED. Similar text exists in product code (`backtest_product.py:1550`), so a legitimate edit to that line would be blocked.

### R2-05 (Medium): pre-push skips every commit reachable from any `refs/remotes/*`
For new branches, `rev-list <tip> --not --remotes` excludes every commit any remote-tracking ref already knows about, on any remote, stale or forged.
- **P3**: commit a secret with `--no-verify`, `git update-ref refs/remotes/origin/zz <that commit>`, `git push origin work:refs/heads/newbranch`. rc 0, PASS, commits_checked 0.
- **P3b**: the secret commit was already pushed with `--no-verify` to a second remote (`mirror`, e.g. a fork or backup). `git push origin work:refs/heads/newbranch2` gives rc 0 PASS. Realistic with a fork remote.
- Fix direction: exclude only `refs/remotes/<this remote>/*` (the remote name is argv[1] of pre-push), or use `git rev-list <tip> --not --exclude=… $(git ls-remote <remote>)`.

### R2-06 (Medium): UTF-16 files bypass the secret scan
- **S5**: `notes.txt` written as UTF-16LE with BOM containing `GITHUB_TOKEN=ghp_…`. rc 0 PASS.
- A blob with NUL bytes is decoded as latin-1, so the token becomes `g\0h\0p\0_…` and no rule matches. PowerShell 5's `>` / `Out-File` writes UTF-16LE by default, and this project's owner and CI are on Windows.
- Fix direction: also scan the blob decoded as utf-16-le/-be when a BOM is present or NUL density is about 50%.

### R2-07 (Low-Medium): env-template placeholder regex accepts real values by prefix
- **S9**: `.env.example` with `BRSAPI_KEY=0f3a9c1e7b2d84a6f9e0c5b1a7d3e8f2c`, `DB_PASSWORD=none_Xk9pL2qRv7mZ4w`, `API_TOKEN=true-9f8e7d6c5b4a39281`. rc 0 PASS.
- `PLACEHOLDER` allows `(…|none|true|0|todo|example|…)[\w.-]*`, so any value that merely *starts* with these words passes. A hex key starts with `0` about 1 time in 16.
- **S10** (limitation): keys whose names contain no KEY/TOKEN/SECRET/… (`BRSAPI=…`, `DATABASE_URL=postgres://radar:Xk9…@db/radar`) pass.

### R2-08 (Medium): handoff head_sha staleness check can be switched off
Each case uses a valid shipped state with head_sha pointing at the scratch code commit; the control case H0 gives rc 0.
- **H1**: `"head_sha": "HEAD"` gives rc 0 PASS. Any revision expression is accepted; `_changes("HEAD","HEAD")` is empty.
- **H1b**: `"head_sha": "work"` (branch name) gives rc 0 PASS.
- **H2**: `"head_sha": null`, **and a later code commit `backend/app/x.py` exists**. rc 0 PASS: the check runs only `if head and isinstance(hs, str)`.
- **H2b**: `"head_sha": 12345` gives rc 0 PASS.
- **H8**: `base_sha` = a nonexistent sha gives rc 0 PASS (base_sha is never validated).
- Fix direction: require `re.fullmatch(r"[0-9a-f]{40}", hs)` and validate base_sha the same way.

### R2-09 (Low): tracebacks remain (NEW-08 claims "no tracebacks")
- **H4**: `tasks[0].id = ["T","X"]` gives `TypeError: unhashable type: 'list'` at `validate_state` line 326 (`tid in ids`).
- **H5**: `tasks[0].status = ["RUNTIME_VERIFIED"]` gives `TypeError: unhashable type: 'list'` at line 330 (`st not in ALLOWED`).
- **T1**: config.py ending with `_x = ` + 300 000 × `-` + `1` gives `MemoryError: Parser stack overflowed` from `ast.parse` in `check_gate_source`, which only catches `SyntaxError`.
- All three exit rc 1, so they fail closed, but none gives a reasoned refusal. `main()` catches only `RuntimeError`.

### R2-10 (Low): the token lookbehind misses tokens glued to a word character
- **S6**: `{"log": "line1\nghp_…"}` (a JSON `\n` escape) gives rc 0 PASS.
- The `_S` lookbehind `(?<![0-9A-Za-z_-])` sees the `n`. Because `redact()` uses the same rules, such a token would also not be redacted if it were ever printed.

### R2-11 (Low / Info): what is not scanned, and the "never prints a secret value" claim
- Never scanned:
  - file names (**S3**: a file named `ghp_…txt` gives rc 0)
  - commit messages (**S4** commit rc 0; **P11** push rc 0)
  - annotated tag messages (**P2b** push rc 0)
- **R1**: `cfg.py` with `DB_PASSWORD = "Xk9#pL2qRv7!mZ4w" +` (syntax error) is refused, but the problem text prints `DB_PASSWORD = "Xk9#pL2qRv7!mZ4w" +` verbatim. The docstring promise ("never prints a secret value") holds only for the documented key formats and should say so.

### R2-12 (Low): protected patterns miss database copies and other env files
- **S11**: all rc 0 PASS for `data/shekar.db.bak`, `data/shekar.db.gz`, `data/shekar.sql`, `data/shekar.db.1`, `.envrc`, `secrets.env`, `backend/prod.env`.

### R2-13 (Medium, delivery integrity): the shipped commit fails its own handoff guard; the test that would catch it was deleted
- `cd /tmp/qa2 && python scripts/exec_guard.py handoff` gives **REFUSED**: `head_sha 3808ef820855 is stale: later commits change non-record files (15, e.g. .githooks/pre-commit)`. `EXECUTION_STATE.json` still has `head_sha=3808ef8…` and `policy_version="EXEC-GUARD-1.1.0 …"`.
- `test_repository_execution_state_passes_handoff_guard` existed at 920dbc0 and was **removed** in 5d74439 (`git diff 920dbc0 HEAD -- backend/tests/test_exec_guard.py`, line `-def test_repository_execution_state_passes_handoff_guard`). So the 61/61 green result no longer covers the real state file.
- The guard docstring cites `docs/execution/QA_GUARD_INDEPENDENT_2026-12-14.md`, which does not exist in the repo.
- If a records-only follow-up commit is planned, it was not in the bundle I was given.

### R2-14 (Info): the policy is applied to all of history on a first push to a remote with no tracking refs
- Pushing branch `qa` (274 commits) to an empty bare remote with no `refs/remotes/*` present gives REFUSED with 34 problems after 15 s (`full_history_push.txt`).
- The problems are historic config versions before the gate pins existed, the 2026-10-02 owner-source additions, one historic fixture `sk-…` in `backend/tests/test_memory_audit_sqlite.py`, and one historic trust label.
- Usability only (mirrors and backups); normal pushes are unaffected.

### R2-15 (Info, design limit): enforcement is client-side only
- `git push --no-verify`, an unstaged edit to `scripts/exec_guard.py` (the hook runs the *worktree* copy), or unsetting `core.hooksPath` disables everything.
- No workflow in `.github/` runs `exec_guard.py` (grep: no matches).
- Fast-forward merges run no hook (P5; the push still catches them).

### Handoff semantics notes (Low, recorded)
- **H3**: executable `docs/execution/payload.py` and a pytest-collectable `docs/execution/test_evil.py` added after head_sha give rc 0. The records-only rule exempts any file type. There is no pytest `testpaths`, so `pytest` from the repo root would collect the test.
- **H6**: all 28 tasks `OPERATIONALLY_VERIFIED` with evidence `"."` plus `declared_complete` gives rc 0.
- **H7**: all tasks `REJECTED` with no reason plus `declared_complete` gives rc 0.
- **H7b**: open tasks changed to `IMPLEMENTED` (untested) plus `declared_complete` gives rc 0.
- **H9**: an arbitrary `policy_version` gives rc 0.

---

## D-05: E2E pacing (static review, browser not run)
- **Limiter still enabled: ACCEPT.**
  - `grep -rn RATE_LIMIT e2e/ scripts/browser_sweep.py .github/workflows/` finds no matches.
  - Repo-wide, `RATE_LIMIT_ENABLED` appears only in `config.py:190` (default `"1"`) and as negative assertions in `backend/tests/test_exec_20261211_frontend_defects.py:105,107`.
  - The W6 step in `windows.yml` (line 165+) sets only `RADAR_E2E_BASE_URL`, and the uvicorn start commands carry no limiter env.
  - No `.env` is created.
- **Reads the real prefixes: ACCEPT.** `python -c "import rate_pacing as r; print(r._limiter_paths())"` returns exactly the 8 heavy and 4 sensitive prefixes in `backend/app/core/rate_limiter.py:57-58`. Bucket keys (per exact path) match the limiter's `heavy:{path}:{ip}` / `sens:{path}:{ip}`. The margins are 110/17/9 against the hard limits 150/25/15.
- Notes (Low):
  1. `_limiter_paths` keeps the *last* `heavy_paths` assignment (in `record()`, line 104), not the one in `check_limit()`. They are identical today; if they ever drift, the enforcing copy is not the one read.
  2. `EXEMPT` is hard-coded rather than read from the middleware's tuple (line 141). It is identical today.
  3. Auth buckets (5/min, 20/h) are not modelled; the sweep does not log in.
  4. `scripts/browser_sweep.py` now also fails on HTTP failures and overflow, which is stricter. Good.
  5. A tablet viewport was added, so the sweep takes longer (one 61 s cooldown plus pacing).
- **Runtime effect (no 429s in W6): NOT-VERIFIED.** I did not run the browser.

---

## Verdict summary
| Item | Verdict |
|---|---|
| G1 | ACCEPT |
| G2 | ACCEPT (residual R2-05) |
| G3 | ACCEPT |
| G4 | ACCEPT |
| G5 | ACCEPT (residual R2-07) |
| G6 | ACCEPT |
| G7 | ACCEPT (residual R2-10) |
| NEW-01 | **REJECT** (R2-01/02/03) |
| NEW-02 | ACCEPT (residual R2-06) |
| NEW-03 | ACCEPT |
| NEW-04 | ACCEPT (caveat R2-11) |
| NEW-05 | ACCEPT |
| NEW-06 | ACCEPT (residual R2-05) |
| NEW-07 | ACCEPT |
| NEW-08 | **REJECT** (R2-08, R2-09) |
| NEW-09 | ACCEPT (residual R2-12) |
| NEW-10 | ACCEPT |
| NEW-11 | ACCEPT (61 passed from root and from backend/) |
| NEW-12 | ACCEPT |
| Closed-gate / verified / trust-label enforcement | **REJECT** |
| Handoff abuse | **REJECT** |
| No tracebacks | **REJECT** |
| Redaction (documented formats) | ACCEPT |
| Merge / octopus / tag / amend / shallow / submodule / huge / rename / symlink | ACCEPT |
| Shipped state passes own handoff | **REJECT** (R2-13) |
| D-05 limiter enabled + real prefixes | ACCEPT (runtime NOT-VERIFIED) |
| **Overall** | **REJECT** |

**What must change before ACCEPT:**
1. Close R2-01, R2-02 and R2-03. The minimum is to check the gate's *effective* closure: pin `_env_bool`'s body, refuse any other write to the gate names (attribute, `__dict__`, `object.__setattr__`, constructor keywords, validators, `os.environ[...]`) in any `.py` under `backend/`, refuse `AI2_ENABLED` / `SCHEDULER_ENABLED` set to a non-zero value in env templates and compose files, pin the `live_verified` / `is_live` return values, and run the gate check whenever a rename's *old* path is config.py.
2. Fix the trust-label rule's annotated form (R2-04).
3. In handoff, require a 40-hex head_sha and base_sha and remove the traceback paths (R2-08, R2-09).
4. Update `EXECUTION_STATE.json` and restore the live-state test (R2-13).

R2-05 and R2-06 should be fixed in the same pass. The rest can be recorded as limitations.

**Not verified:** Windows / Git-for-Windows hook behaviour; the real browser run of D-05; GitHub server-side behaviour (all remotes were local bare repos).
