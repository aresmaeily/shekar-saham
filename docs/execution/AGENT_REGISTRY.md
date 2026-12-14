> **Superseded 2026-12-14 (owner directive §2):** one accountable lead programmer executes; the 17 governance roles are review checklists; independent QA is a separate read-only reviewer context (never self-certified). The six-agent table below is kept as history of the 2026-12-11 stage. Hooks now: pre-commit, pre-merge-commit, commit-msg, pre-push (EXEC-GUARD-1.3.0) + CI re-check. The product's governed Multi-Agent capability (AI-MA) is unaffected.

# AGENT REGISTRY — six logical agents (EXEC-2026-12-11)

Topology: Human Authority → Governor/Policy Gate (`scripts/exec_guard.py`, policy `EXEC-GUARD-1.0.0`) → Agent 1 Orchestrator → bounded specialists (agent-as-tool, max 2 levels, no peer-to-peer, no autonomous spawning) → evidence/artifacts (`docs/execution/`, local evidence bundle) → advisory result → owner approval.
The 17 governance roles are responsibility lenses, not 17 runtimes. Runtime used this stage: the Hark agent runtime (one orchestrating agent with sandboxed shell, git, GitHub API read, headless Chromium via Playwright; bounded sub-agents available). It is **not** Claude Code/Codex: no `.claude/` hook syntax was used; lifecycle hooks are git hooks + the guard script, which any runtime can call.

| Agent | Roles | Purpose | Allowed tools | Disallowed | Repo scope | Authority boundary | Budget / timeout / retry | Output schema | Evidence required | Failure behavior |
|---|---|---|---|---|---|---|---|---|---|---|
| A1 Orchestrator | 1,2,3,4 (+12 supervision) | own EXECUTION_STATE, decompose, assign, review, release control | read all; edit `docs/execution/*`; git branch/commit; GitHub read | merge, push to main/release/web-rc1, gate changes, owner approvals | both docs + registry | not financial truth; not an approval authority | one stage per session; ≤2 retries per task then escalate | EXECUTION_STATE.json task rows | registry row per claim | record blocker, continue independent work |
| A2 Auditor | 5,6,16,17 | independent repo/evidence/doc audit, provenance, decision register | git log/diff, GitHub API read, grep, checksum | code edits outside docs | read-only on code | may REJECT unsupported claims | read-only; no retry limit on reads | findings list {claim, evidence, verdict} | SHA + path + command | REJECTED status with reason |
| A3 Data/Fundamental | 7,8,9 | source registry, identity, freshness, PIT dossier, TabloKhani reference | deterministic Python, fixtures | activating any live source, credentials in files | `backend/app/data`, `domain`, `services/*source*` | no source admission (Two-Key) | synthetic/paper only | patch + tests + source rows | retrieval evidence for any coverage claim | fail-closed, typed refusal |
| A4 Quant/AI | 10,11 | deterministic engines, backtest/WFO/forward, research loop, AI-1..AI-7 | deterministic Python, seeded synthetic data | LLM in place of calculations, AI2 real-data run, promotion | `engines`, `services/ai*`, research memory | advisory only; G2 + owner for AI-2 | budgets from config; no self-modification | patch + tests + digests | reproducibility digest | refuse with typed reason |
| A5 Engineer | 12,13 | write software, CI, Docker, Electron, Android, fixes | edit code/tests/workflows on feature branch; run app; pyflakes; pytest | force-push, history rewrite, touching PR #2, gate flips to pass tests | whole repo on feature branch | change proposals only; owner merges | targeted tests per change, full battery before commit | commits + changed-file list | passing test command + output | fix forward, never weaken assertions |
| A6 QA/Security | 14,15 | independent reproduction, real-browser journeys, security, release artifacts | run app + Playwright, pip-audit, secret scan, probes | reusing A5 results as evidence | read-only + new tests | ACCEPT/REJECT per feature | independent re-run of consequential claims | verdict table | screenshots, logs, junit | REJECT with repro steps |

## Skills (Hark specialties) used and their assignment
- `_system/github-cli` — A1/A2 (repo, PR, checks, artifacts reads). Origin: Hark system skill; tools: `apicall github` with the connected account; no network beyond GitHub API; reviewed 2026-12-11.
- Project specialty "project-doc" (Hark project skill for this project) — A1 standing brief / resume rules.
- No third-party skill or MCP server was installed (none needed; installing unreviewed skills is prohibited by §5.1).

## Hooks (see `scripts/exec_guard.py`)
| Lifecycle point | Mechanism | Checks |
|---|---|---|
| before commit | `.githooks/pre-commit` | protected paths (data DBs/backups/cache, .env, keys), credential patterns (value withheld), closed gate defaults, immutable owner sources, pyflakes |
| before push | `.githooks/pre-push` | refuse main / release/web-rc1 (PR #2), branch deletion, non-fast-forward; closed gates |
| stop / compaction | `python scripts/exec_guard.py handoff` | EXECUTION_STATE schema, status vocabulary, next_action on every non-terminal task, exact blocker on OWNER_GATED/BLOCKED, refuses declared_complete with open unblocked tasks; HANDOFF.md present |
| after modification | targeted pytest + pyflakes + `node --check` (run by A5, recorded in HANDOFF) | — |
Enable once per clone: `git config core.hooksPath .githooks`.
