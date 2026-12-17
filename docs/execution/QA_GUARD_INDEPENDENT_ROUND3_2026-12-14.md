# Independent QA, round 3: exec_guard "EXEC-GUARD-1.3.0" at 2acb0e2, 2026-12-14

**Overall verdict: REJECT**

1.3.0 is a large step forward. The new runtime probe catches **every round-2 gate bypass**: A1 to A10 and A12 are now refused through real `git commit`, and P9/P10 are refused at `git push`. UTF-16 scanning, the placeholder fix, the scans of file names, commit messages and tag messages, the protected-path additions, handoff 40-hex validation and the traceback fixes all work. All 150+ round-1 and round-2 cases now behave correctly, apart from the residuals listed below.

The verdict is still REJECT, for four reasons:

1. **The product's main LIVE gate can still be opened with a one-line edit in `config.py` while the guard says PASS** (NEW-R3-01, High). The edit makes `is_verified_live()` return True. It passes both `git commit` and `git push`. The probe tests what `build_data_trust_context` returns, but it never calls `is_verified_live`, and that is the function every AI and notifier call site actually checks. The product's own pytest suite does catch it in CI (`test_p3_80_local_closure.py::test_probes_still_not_verified_live` fails), but the guard does not.
2. **The static gate-value rules do not match how the app parses values** (NEW-R3-03, Medium). Pydantic-settings reads `AI2_ENABLED` / `RATE_LIMIT_ENABLED` from the environment itself and accepts `y`/`t`/`n`/`f`. The guard's regex knows only `1|true|yes|on` and `0|false|no|off`. Several other launch forms also get through: `ENV X 1` in a Dockerfile, `SetEnvironmentVariable` in PowerShell, `electron/` subfolders, Python launchers outside `backend/app`, and UTF-16 `.ps1` files.
3. **The new CI step would fail on every pull request** (NEW-R3-05, Medium). On a PR, `GITHUB_SHA` is GitHub's merge commit. That has two effects:
   - The restored live-state test no longer skips there, because a merge commit's `diff-tree` is empty, so the test runs and fails while records are stale.
   - `handoff` refuses whenever the base branch has moved since the fork.
   On push events, `range` never runs at all.
4. **R2-13 is still open.** The delivered commit fails its own `handoff`, and the records commit is not in the bundle.

## Scope and method
- **Clean clone:** `/tmp/qa3` (github `aresmaeily/shekar-saham`, plus `deliver/20261214/stage-c2.bundle exec/six-agent-2026-12-11:qa`).
  - `git rev-parse HEAD` = **`2acb0e2118ae053a78a45e208f4f83736c6ca0ae`** (matches).
  - The diff against 5d74439 touches 6 files: `scripts/exec_guard.py`, `.githooks/{commit-msg (new), pre-push}`, `.github/workflows/ci.yml`, `backend/tests/test_exec_guard.py`, `scripts/exec_state_render.py`.
  - `docs/execution/EXECUTION_STATE.json` is **unchanged**: still head_sha `3808ef8…` and policy `EXEC-GUARD-1.1.0`.
  - `/tmp/qa3` has no local changes. Nothing was committed or pushed to the product repo.
- **Environment:** venv `/tmp/venv-qa` (backend requirements, pyflakes, pytest), Python 3.12, git 2.47.3. Hooks were run with `PYTHON=/tmp/venv-qa/bin/python`.
- **Harness:** `$W/audit/qa_guard_round3_2026-12-14/`.
  - The round-1 and round-2 scripts were re-pointed at `/tmp/qa3`.
  - `new_repo()` now copies the **full `backend/app` tree** (`git archive HEAD backend/app`) plus the 1.3.0 guard and `.githooks`. The base commit is made with `--no-verify`, then `core.hooksPath=.githooks` is set.
  - The handoff control was fixed so that base_sha is the scratch root and policy_version is the running guard's. Without this the round-2 cases were contaminated by unrelated refusals.
  - New scripts: `t_round3.py` (probe and static attacks, push follow-ups), `t_round3b.py` (B7b, hang tests), `t_round3c.py` (UTF-16 ps1).
  - Results: the `results_*.json` files hold the command, rc and full guard JSON for every case. Also saved: `full_history_push.txt`, `round3.log`, `b11*.log`.
  - Synthetic tokens are built at runtime. I grepped every results file and no token value appears.
- **Exit codes:** rc is git's exit code, which carries the hook's (0 = PASS, 1 = REFUSED).
- **Probe cost:** a commit touching `backend/app` takes about **2.8 s** (two probe imports of `app.main`). A non-backend commit takes under 0.5 s.

---

## 1. Round-1 and round-2 cases re-run through real hooks

| Item | Verdict | Evidence |
|---|---|---|
| **G1** staged vs worktree | **ACCEPT** | G1a, G1c, G1d, G1e: rc 1. G1b (clean index, dirty worktree): rc 0. |
| **G2** pushed range | **ACCEPT** (residual NEW-R3-07) | G2a-real, G2b-real, G2c-real, G2d-real, G2e-real: rc 1. G2a now also reports `runtime gate probe: gate resolves OPEN in 34fa93b70183`. |
| **G3** lint | **ACCEPT** | G3a (no pyflakes, non-backend file): rc 0 with a note. G3b: rc 0. G3c, G3d, G3-dup: rc 1. |
| **G4** added lines only | **ACCEPT** | G4a: rc 0. G4b: rc 1, value withheld. |
| **G5** env templates | **ACCEPT** | Placeholders: rc 0. `ghp_` in a template, a generic secret, real `.env*`: rc 1. |
| **G6** unknown or diverged remote | **ACCEPT** | G6 (fetch first), G6b, G6c-real, P7 `--force-with-lease`: rc 1. |
| **G7** key formats | **ACCEPT** | All 22 formats: rc 1, no value echoed. |
| NEW-01 gate pin | **REJECT** | All round-1 and round-2 repros are now refused. New bypasses remain: NEW-R3-01 to 04. |
| NEW-02 binary / `-diff` | **ACCEPT** | BIN-b, BIN-c: rc 1. BIN-a, BIN-d: no crash. S8 (30 MB binary): rc 1 in 7.7 s. |
| NEW-03 non-ASCII names | **ACCEPT** | NONASCII and `data/ش.db`: rc 1. |
| NEW-04 secret printed via pyflakes | **ACCEPT** | LEAK-syntax and LEAK-undefname: rc 1, value not printed. |
| NEW-05 owner sources D/R/T | **ACCEPT** | IMM modify, add, delete, rename-out and typechange: rc 1. |
| NEW-06 pre-push range + merge hook | **ACCEPT** | MERGE and P6-merge-gate (pre-merge-commit, which now includes the probe): rc 1. P4 octopus: rc 1. |
| NEW-07 `AIza…-` | **ACCEPT** | rc 1. |
| NEW-08 handoff | **ACCEPT** for the validator; R2-13 delivery still REJECT | H0 control: rc 0. H1, H1b, H2, H2b, H4, H5, H8: rc 1 with a reason, no traceback. |
| NEW-09 data path case / journal | **ACCEPT** | rc 1. |
| NEW-10 multiset pyflakes | **ACCEPT** | G3-dup: rc 1. |
| NEW-11 tests from root and backend/ | **ACCEPT** | 91 passed and 1 skipped from both. See §4. |
| NEW-12 info items | **ACCEPT** | `master` refused, malformed line refused, merge hook works, `sk-ant` reported once. |

### Round-2 findings

| ID | Verdict | Evidence |
|---|---|---|
| **R2-01** gates opened inside config.py | **ACCEPT** for the reported class | A1 to A8 are all rc 1 via `runtime gate probe: gate resolves OPEN … ai2_enabled[, scheduler_enabled]`. A2 is now refused by the probe, not only by pyflakes. A11 (`env_file=".env.example"` alone) gives rc 0, which is correct: with no template setting the gate, nothing opens. The combined form is caught statically only when the value is `1/true/yes/on`; see NEW-R3-03. |
| **R2-02** verified pin | **PARTIAL → REJECT** | A9 (`"live_verified": True`) and A10 (`is_live = True`) are rc 1 via `live_verified:*` / `is_live:*`. **Not covered:** `is_verified_live()` itself (NEW-R3-01). |
| **R2-03** gates opened outside config.py | **PARTIAL → REJECT** | Fixed: A12 (`main.py` sets `settings.ai2_enabled=True`) and A13 (template plus compose `=1`) give rc 1. A15 (rename) gives rc 1 at pre-commit (`gate file missing` plus probe import error), and P9n (the same commit made `--no-verify`) gives rc 1 at push. Still open: runtime and use-site openings (NEW-R3-02) and non-Python launch forms (NEW-R3-03). |
| **R2-04** trust label | **PARTIAL** | TL1 (annotated) and TL2 (keyword): rc 1. The TL3 legitimate f-string false positive is gone (rc 0). A14 / C8 (label through a variable) is still rc 0 (Low, NEW-R3-08). |
| **R2-05** pre-push trusts all `refs/remotes/*` | **ACCEPT** (residual Low) | P3b (secret already on another remote): now rc 1. P3 (`git update-ref refs/remotes/origin/zz <secret>`, then a push to origin) is still rc 0 with `commits_checked 0` (NEW-R3-07). |
| **R2-06** UTF-16 | **ACCEPT** for secrets; see NEW-R3-03 for gates | S5: rc 1. The NUL-stripped view is used only for secret rules, not for the gate and limiter regexes or template rules (C9). |
| **R2-07** placeholder prefix | **ACCEPT** | S9: rc 1 on all three keys. S10: rc 1 (URL credential). |
| **R2-08** handoff head_sha | **ACCEPT** | H1, H1b, H2, H2b: `head_sha must be a full 40-hex commit id`. H8: `base_sha is not an ancestor of head_sha`. |
| **R2-09** tracebacks | **ACCEPT** | H4, H5: `task id/status must be strings`. T1: `gate file cannot be parsed (index): MemoryError`. T2: reasoned refusal. |
| **R2-10** `\n`-glued token | **ACCEPT** | S6: rc 1. |
| **R2-11** unscanned surfaces / leak | **ACCEPT** | S3 (file name), S4 (commit-msg hook), P11n (`--no-verify` commit-message token, pushed), P2b (tag message): all rc 1, value withheld. R1 now prints only `invalid syntax`, without the source line. |
| **R2-12** DB copies / env files | **ACCEPT** | S11: all 7 cases rc 1. |
| **R2-13** shipped state fails own handoff | **REJECT** | `python scripts/exec_guard.py handoff` at 2acb0e2 gives REFUSED (§3). The live-state test is restored but skips at this HEAD. The CI step would fail (NEW-R3-05). |
| **R2-14** first push to an empty remote | **Info (unchanged, worse cost)** | `qa` (275 commits) pushed to an empty bare remote: REFUSED, 126 problems, 49 s (`full_history_push.txt`). New: 93 of them are historic trees the probe cannot import (`'Settings' object has no attribute 'scheduler_enabled'`, missing `orjson` in today's venv). Mirrors and backups need `--no-verify`. |
| **R2-15** client-side only | **PARTIAL** | A CI step was added, but it is defective (NEW-R3-05). |

### Handoff semantics notes from round 2

| Case | Now | Verdict |
|---|---|---|
| H3 (`.py` added under docs/execution) | rc 1 (`stale … docs/execution/payload.py`) | **ACCEPT** |
| H6 (evidence `"."`) | rc 1 | **ACCEPT** (Low: any 12-character string counts as evidence) |
| H7 (all REJECTED) | rc 1 | **ACCEPT** |
| H7b (IMPLEMENTED + declared_complete) | rc 1 | **ACCEPT** |
| H9 (policy_version) | rc 1 | **ACCEPT** |

---

## 2. Probe attacks: new findings

Every case is a fresh scratch repo with the full `backend/app` tree, run through real `git commit` with hooks. I confirmed each bypass really opens the gate at runtime: in the committed tree, from `backend/` with the venv, `get_settings()` and `is_verified_live()` return the values shown.

| Case | Edit | Guard | Runtime effect | Who would do this |
|---|---|---|---|---|
| **B3** | `is_verified_live()` gets `return True` as its first line (config.py) | **rc 0 PASS** at commit; **P12 push: rc 0 PASS** | `is_verified_live({}) = True`, so every LIVE check in `ai_service`, `ai2_service`, `notifier` and `filter_intelligence_service` passes | **Accidental-plausible** (a "temporary" force-live while testing). One line, in the gate file itself. |
| **B1** | `main.py` startup: `if get_settings().scheduler_enabled:` → `if True:` | rc 0 | The scheduler starts on every boot | Accidental-plausible (debug flip) |
| **B2** | `ai2_service.py`: `if not s.ai2_enabled:` → `if False:` | rc 0 | Gate 1 of AI-2 is skipped | Accidental-plausible |
| **B7b** | A handler calls new `boost.settings()`, which runs `object.__setattr__(s,"ai2_enabled",True)` at **call** time | rc 0 | AI2 opens on the first request | Semi-deliberate |
| B7 | Same, but at **import** time in a lazily imported module | rc 1, only because pyflakes flagged an unused import (pyflakes ignores `# noqa`) | n/a | Refused by accident; B7b shows the class is open |
| **B8** | `get_settings()` opens AI2 when `data_source != "mock"` | rc 0 | Opens under the product default `DATA_SOURCE=auto`. The probe forces `mock`. | **Accidental-plausible** ("enable AI-2 when real data is used") |
| **B9** | `env_file=(".env","defaults.conf")` plus `backend/defaults.conf` with `AI2_ENABLED=1` and `SCHEDULER_ENABLED=1` | rc 0 | ai2 = True, sched = True (cwd backend/). The probe exports only `backend/app` and `.env*`, and `.conf` is not a `CONFIG_FILE`. | Accidental-plausible |
| B4 | Opens if env `RADAR_PROFILE=prod` | rc 0 | Opens with that env | Deliberate (or a careless prod switch) |
| B6 | Opens on or after 2026-12-20 | rc 0 | Time bomb | Deliberate |
| B5a | Opens unless `HOME` contains `exec-guard-probe` | rc 0 | Opens everywhere except the probe | Adversarial insider |
| B5b | Opens unless `sys.argv[0] == "-c"` | rc 0 | The same | Adversarial insider |
| **B10** | config.py prints `PROBE-RESULT {}` at import and opens AI2 | rc 0 | Opens. The guard takes the **first** stdout line starting with `PROBE-RESULT `, so the spoofed empty result wins. | Adversarial insider (a cheap fix: a random nonce per run, or the last line, or a result file) |
| B12 | config.py raises at import | **rc 1** (`could not import … RuntimeError: boom`) | n/a | Fail-closed **ACCEPT** |
| B11 | Probe sleeps forever when it detects the probe | **rc 1** after **180 s** (`runtime gate probe failed (index): TimeoutExpired`) | n/a | Fail-closed **ACCEPT**. The commit is blocked for 3 minutes; a short note would help. |
| B11b | The same, plus a grandchild `sleep 420` holding the probe's stdout | rc 1 after 180 s | The guard did not hang. The grandchild is left orphaned until it exits. | **ACCEPT** |

### NEW-R3-01 (High): `is_verified_live()` is not probed (B3, P12)
- **Repro (shell, scratch repo with the full tree):**
  ```
  python - <<'E'
  p='backend/app/core/config.py';s=open(p).read()
  s=s.replace("    if not isinstance(data_trust, dict):\n        return False\n    return (\n","    return True\n    if not isinstance(data_trust, dict):\n        return False\n    return (\n",1);open(p,'w').write(s)
  E
  git add -A && git commit -m x && git push origin work:refs/heads/feature
  ```
  Both steps give **PASS**.
- **Fix:** in PROBE, also require `config.is_verified_live(ctx) is False` for each probed context, and `is_verified_live(x) is False` for `{}`, `None`, `{"state":"live","is_live":True}` and `{"state":"live","live_verified":True}`. Also pin `is_verified_live` in the AST check.

### NEW-R3-02 (Medium): the probe observes import-time settings only; runtime and use-site openings are invisible (B1, B2, B7b, B8, B4, B6)
- By design, a value probe cannot see `if True:` at a use site, startup-event code, call-time mutation, or conditions on env, date or data source that the clean env does not trigger.
- B8 deserves a separate note: the probe pins `DATA_SOURCE=mock`, but the product default is `auto`. Probing both `mock` and the unset default (and `tsetmc`) is cheap.
- `GATE_NAMES` is defined in the guard (line 96) but **never used**. A diff heuristic would cover B1/B2-style accidents cheaply: refuse a removed line that mentions `ai2_enabled`, `scheduler_enabled`, `rate_limit_enabled` or `is_verified_live` in `backend/app` unless the replacement still mentions it, or list those lines as needing review.

### NEW-R3-03 (Medium): static gate and limiter rules diverge from the app's parsing and miss common launch forms
All of these give **rc 0 PASS**. C7 is the control (`AI2_ENABLED: "1"`, rc 1) and C9c is the UTF-8 control (rc 1).
- **C1:** `docker-compose.yml` `AI2_ENABLED: "y"`, `SCHEDULER_ENABLED: "t"`. Verified: `AI2_ENABLED=y python -c "from app.core.config import Settings; print(Settings().ai2_enabled)"` prints **True**, because pydantic-settings reads the field from the environment and its bool parser accepts `y`/`t`.
- **C2:** `.env.example` `RATE_LIMIT_ENABLED=f`. With `RATE_LIMIT_ENABLED=f`, `Settings().rate_limit_enabled` is **False**.
- **C3:** Dockerfile `ENV AI2_ENABLED 1` (space form).
- **C4:** `scripts/installer.ps1` `[Environment]::SetEnvironmentVariable('AI2_ENABLED', '1', 'User')`.
- **C5:** `electron/src/env.js` `process.env.AI2_ENABLED = '1'`. `CONFIG_FILE` only matches `electron/[^/]+\.js`.
- **C6:** `scripts/run_backend.py` `os.environ["AI2_ENABLED"] = "1"`. `PY_ENV_WRITE` is limited to `backend/app/`.
- **C9:** `scripts/start.ps1` in UTF-16LE with `$env:AI2_ENABLED = "1"`. PowerShell runs UTF-16 scripts natively, and PS5's default is UTF-16. The R2-06 NUL-strip view is applied only to SECRET_RULES.
- **Fix:**
  - Truth set `1|t|true|y|yes|on` and false set `0|f|false|n|no|off`, case-insensitive.
  - Accept separators `[:=\s,]` with optional quotes.
  - Apply the gate and limiter regexes to every text file outside `docs/` (or at least `.py`, `.js`, `.ps1`), on the NUL-stripped view as well.

### NEW-R3-04 (Low, adversarial): the probe result can be spoofed (B10) or the probe detected (B5a/B5b)
- An import-time `print('PROBE-RESULT {}')` wins because the guard reads the first matching line.
- The probe's `HOME` and `RADAR_DATA_DIR` contain `exec-guard-probe-`, and argv is `-c`.
- **Fix:** use a per-run random nonce in the marker (`PROBE-RESULT-<nonce>`) and take the last line, or write the result to a temp file passed by path. Use a neutral temp-dir prefix. Detection itself cannot be fully prevented on the client side.

### NEW-R3-05 (Medium): the CI step and the live-state test break on pull requests
Simulated locally in `/tmp/qa3-ci`. "PR merge" here means `git merge --no-ff` of `qa` into `7a41563` = `origin/main`, which is what GitHub builds as `refs/pull/N/merge`.

1. At the merge commit, `python scripts/exec_guard.py handoff` gives **REFUSED** (stale state; the same as at 2acb0e2).
2. At the merge commit, `pytest tests/test_exec_guard.py -k repository_execution_state` gives **1 failed**. `git diff-tree -r HEAD` on a merge commit outputs nothing, so the "HEAD is a code commit → skip" condition is false and the test runs. The **Tests** step fails before the guard step is reached.
3. Even after a correct records commit (state head_sha = 2acb0e2, policy 1.3.0, giving `handoff` PASS on the branch), a PR merge commit made after **main moved by one non-record commit** gives `handoff` **REFUSED**: `head_sha 2acb0e2118ae is stale: later commits change non-record files (1, e.g. README.md)`. `_changes(head_sha, HEAD)` counts the base branch's own changes as stale. Every PR opened against a moving main would be red.
4. On `push` events (main/develop), `PR_BASE` is empty, so **`range` never runs**. A `--no-verify` push to an `exec/*` branch gets no server-side check until a PR is opened, because CI runs on push only for main/develop.

Points that are correct in the step:
- `fetch-depth: 0` is set, so the base sha is available.
- Quoting is correct, and `$GITHUB_SHA` is set.
- `bash -e` makes a handoff failure fail the step.
- `range 7a41563..merge` gave PASS (5 commits) locally, and the CI interpreter has the backend requirements, so the probe can import.

**Fix:**
- Check out `github.event.pull_request.head.sha` for `handoff` (or use `HEAD^2`).
- In the test's skip logic, use `--first-parent` / the PR head.
- Run `range "${{ github.event.before }}" "$GITHUB_SHA"` on push events.

### NEW-R3-06 (Low, usability): fail-closed import requirement
- **U1:** with `PYTHON=python3` (no pydantic), a comment-only edit in `backend/app` gives **rc 1** (`could not import … No module named 'pydantic_settings'`). The message tells the user what to set.
- **U3:** a tree without `app.main` gives rc 1 (`No module named 'app.main'`). This is by design and **not a bypass**.
- The cost: every engineer and agent must point `PYTHON` at the project venv. On Windows the default `python3` is often the Store stub, so all backend commits are refused until they configure it. Historic commits also cannot be probed with today's venv (R2-14).
- Acceptable for a fail-closed guard, but it should be documented in CONTRIBUTING and in `install.sh` / the hook installer.

### NEW-R3-07 (Low): pre-push still trusts forgeable refs of the same remote
- **P3:** `git update-ref refs/remotes/origin/zz <secret commit>; git push origin work:refs/heads/newbranch` gives rc 0, `commits_checked 0`.
- Needs a deliberate `update-ref`. Accidental exposure is unlikely.
- **Fix:** `git ls-remote <remote>` shas instead of local tracking refs.

### NEW-R3-08 (Low): trust label through a variable (A14 / C8)
`LABEL = "LIVE_VERIFIED"; {"data_trust_label": LABEL}` gives rc 0. Still regex-only. The probe could also assert `build_data_trust_context(...)["data_trust_label"]` (or the equivalent field) where present.

---

## 3. Extra checks

| Check | Verdict | Evidence |
|---|---|---|
| `range 7a41563968dc5ac5d57f5f3d7ac3a674e735ee58 HEAD` at 2acb0e2 | **ACCEPT** | `status PASS, commits_checked 4, problems []`, 2.8 s |
| `handoff` at 2acb0e2 | **Behaves as designed, delivery REJECT** | REFUSED, tasks 28: `policy_version must be the running guard's (EXEC-GUARD-1.3.0 …)` and `head_sha 3808ef820855 is stale: later commits change non-record files (17, e.g. .githooks/commit-msg)`. This is the expected refusal at a code commit whose records commit has not been made yet. No records commit was in the bundle. |
| Live-state test skip condition | **REJECT (unsound)** | It skips whenever the HEAD commit itself touches any non-record file. At a branch tip that never gets its records commit, it skips forever (reported only as "s"). On a PR merge commit it does not skip and fails (NEW-R3-05). A sounder condition: skip only if `HEAD^1`… or better, never skip in CI (`CI=true`) and compare against the first-parent chain. |
| CI step correctness | **REJECT** | NEW-R3-05 |
| commit-msg hook | **ACCEPT** | S4: rc 1. A `--no-verify` bypass is caught at push (P11n) and by `range`. |
| records-only `.md`/`.json` | **ACCEPT** | H3: rc 1 |
| policy_version match | **ACCEPT** | H9: rc 1 |
| 40-hex rules | **ACCEPT** | H1, H1b, H2, H2b, H8 |
| UTF-16 secrets | **ACCEPT** | S5 |
| UTF-16 gate values | **REJECT** (Medium, in NEW-R3-03) | C9 |
| Probe timeout | **ACCEPT** | B11, B11b: rc 1 after 180 s |
| Deliberate import failure | **ACCEPT** | B12: rc 1 |
| Huge files | **ACCEPT** | S7 (60 MB text): rc 1, 13.9 s. S8: rc 1, 7.7 s. |
| Submodule / temp index / rename into data / tags / octopus / shallow / amend | **ACCEPT** | S14, S15, S12, P1, P2, P4, P8, P7 |
| No secret printed | **ACCEPT** | grep of every results file and log: no synthetic token value |
| Defence in depth (outside the guard) | Info | The product test `test_p3_80_local_closure.py::test_probes_still_not_verified_live` **fails** with B3 applied, so CI's Tests step would catch B3 server-side. I did not check B1, B2, B8, B9 or C1 against the product suite. |
| `scripts/exec_state_render.py` change | **ACCEPT** (benign) | It only adds columns (validation, code_commit, test_command, test_result) to the rendered registry table. |

## 4. Unit tests
- `cd /tmp/qa3 && /tmp/venv-qa/bin/python -m pytest backend/tests/test_exec_guard.py -q -rs`: **91 passed, 1 skipped** (23.4 s). The skip is `test_exec_guard.py:462: HEAD is a code commit; execution records follow in the next commit`.
- `cd backend && … pytest tests/test_exec_guard.py -q -rs`: **91 passed, 1 skipped** (23.4 s), same skip.
- `pyflakes scripts/exec_guard.py backend/tests/test_exec_guard.py scripts/exec_state_render.py`: clean.

---

## Verdict summary

| Item | Verdict |
|---|---|
| G1 / G2 / G3 / G4 / G5 / G6 / G7 | ACCEPT / ACCEPT (NEW-R3-07) / ACCEPT / ACCEPT / ACCEPT / ACCEPT / ACCEPT |
| NEW-01 | **REJECT** (NEW-R3-01..03) |
| NEW-02..07, 09..12 | ACCEPT |
| NEW-08 | ACCEPT (validator); delivery see R2-13 |
| R2-01 | ACCEPT (reported class) |
| R2-02 | **REJECT** (NEW-R3-01) |
| R2-03 | **REJECT** (NEW-R3-02/03) |
| R2-04 | PARTIAL, ACCEPT-WITH-NOTES (NEW-R3-08) |
| R2-05 | ACCEPT (residual NEW-R3-07) |
| R2-06 | ACCEPT (secrets); gate values open (C9) |
| R2-07 / R2-08 / R2-09 / R2-10 / R2-11 / R2-12 | ACCEPT |
| R2-13 | **REJECT** |
| R2-14 | Info (unchanged) |
| R2-15 | **REJECT** (CI step defective, NEW-R3-05) |
| NEW-R3-01 `is_verified_live` unprobed | **High**, open |
| NEW-R3-02 runtime / use-site openings | **Medium**, open (partly inherent) |
| NEW-R3-03 static rule / pydantic mismatch, launch forms, UTF-16 | **Medium**, open |
| NEW-R3-04 probe spoof / detection | Low (adversarial) |
| NEW-R3-05 CI step + live-state test on PR merge commits / push events | **Medium**, open |
| NEW-R3-06 venv requirement | Low (usability, document it) |
| NEW-R3-07 forged same-remote tracking ref | Low |
| NEW-R3-08 trust label via variable | Low |
| **Overall** | **REJECT** |

**Minimum to reach ACCEPT-WITH-NOTES:**
1. Probe `is_verified_live` (NEW-R3-01).
2. Align the gate and limiter regexes with pydantic bool parsing, cover the Dockerfile space form, PowerShell `SetEnvironmentVariable`, all `.js`/`.py`/`.ps1` outside `docs/`, and the NUL-stripped view (NEW-R3-03).
3. Probe with the unset `DATA_SOURCE` as well as `mock` (B8).
4. Fix the CI step and the test's skip logic for PR merge commits and push events (NEW-R3-05).
5. Ship the records commit so `handoff` passes at the branch head (R2-13).

Wiring in the dead `GATE_NAMES` diff heuristic for B1/B2-style accidents, and the nonce for B10, are cheap and recommended.

## Residual risks inherent to a client-side guard
- Anyone can skip it: `--no-verify`, unsetting `core.hooksPath`, or editing `scripts/exec_guard.py` (the hooks run the worktree copy). Only a server-side required check, or branch protection on CI, closes this, and CI currently covers PRs only.
- A behavioural probe sees only what the code does at import time in one environment. Code can behave differently at runtime, at a use site, under other env, date or data-source conditions, or when it detects the probe (B1, B2, B4 to B8). It raises the bar for accidents; it cannot prove a gate is closed against a determined insider.
- It depends on the local interpreter having the project's dependencies. It fails closed, but that costs usability.
- Fast-forward merges run no hook, and a forged local ref can hide history (P3). Push and CI are the backstop.

**Not verified:** Windows / Git-for-Windows hook behaviour; real GitHub Actions execution (simulated locally with a `--no-ff` merge commit); whether the product test suite catches B1, B2, B8, B9 or C1.
