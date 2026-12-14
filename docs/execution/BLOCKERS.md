# BLOCKERS — all current blockers are owner-controlled or environmental (mirror of OWNER_BLOCKERS.md, EXEC-2026-12-14)

Nothing here is resolved by engineering. Each row: the exact decision, and the phases/tasks it blocks.

| # | Item | Exact owner decision / action | Blocks |
|---|---|---|---|
| 1 | **Repository write access** (connector `aresmaeily2` is pull-only, re-verified 2026-12-14) | Install the Hark GitHub App on `aresmaeily` with `shekar-saham` selected, OR add `aresmaeily2` as collaborator (Write), OR push the delivered bundle yourself (HANDOFF.md) | P0-V close: T-0V-05/06/07 (exact-SHA CI, Docker, Windows, installer), draft PR; every later phase's CI evidence |
| 2 | **Canonical repository confirmation** | Confirm `aresmaeily/shekar-saham` is the canonical RADAR BOURSE repo and state the role of `Hhh1370/radar-bourse` (verified unrelated history; see EXECUTION_STATE.repository_identity) | any write to a repo other than shekar-saham (none planned) |
| 3 | **Installer artifact** — 14102072416 (7a41563) **expired 2026-12-14 09:42 Tehran** | none needed for the old one; a new artifact will be produced by build-installer once #1 is resolved | owner-device test (#4) |
| 4 | **Owner-device install / upgrade / rollback / uninstall (R-1/R-2) + code signing** | Run OWNER_WINDOWS_INSTALL_GUIDE_FA with the NEW exact-SHA artifact; decide on a signing certificate | T-OG-DEVICE; Windows installation acceptance (never claimed without it) |
| 5 | **Branch protection (ruleset) on main** | Settings → Rules: require test-backend, build-docker, windows-validation, build-installer; block force-push and deletion (needs admin; API returned 403 to this account) | T-OG-RULES; server-side enforcement of the merge policy |
| 6 | **Vercel** (failing status on main, non-gating) | Disconnect vercel[bot] (recommended: FastAPI monolith ≠ Vercel static) OR provide a staging host | T-OG-VERCEL; release hygiene |
| 7 | **G2 acceptance + real-data AI-2** | Record owner acceptance of the G2 package AND decisions D-A2-1..7; AI2_ENABLED stays 0 until then. A G2 verdict file alone authorizes nothing | AI-2 real-data runs; AI-MA/AI-3..AI-7 real-data paths |
| 8 | **LLM provider + secret manager** | Decide P-1..P-10 (provider, terms, data policy, budget); provision the key in a secret manager (never in the repo) | AI-MA live specialists (T-OG-PROV); no purchase is made by engineering |
| 9 | **Live market sources (R-3/R-7, Two-Key)** | Two-Key authorization + entitlement/terms per source | P1 live slice beyond SYNTHETIC_OR_PAPER; AI-6 external intelligence; AI-1/AI-5 continuous monitoring (T-OG-LIVE) |
| 10 | **Scheduler activation (OA-4)** | Separate owner act on the owner device; SCHEDULER_ENABLED stays 0 | AI-5 proactive runs; AI-7 recurring audit (T-OG-SCHED) |

## Environmental (not product defects)
- No Docker daemon, no Windows host, no Android SDK in the execution sandbox → Docker/Windows/installer evidence comes only from CI on a pushed SHA.
- Chromium system libraries had to be installed in the sandbox on 2026-12-14 (`playwright install-deps chromium`); the first clean-checkout E2E attempt failed for that reason only (recorded, not a product defect).
