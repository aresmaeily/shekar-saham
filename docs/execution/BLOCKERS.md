# BLOCKERS — mirrors OWNER_BLOCKERS.md (all current blockers are owner-controlled or environmental)

| # | Blocker | Exact owner action | Unblocks |
|---|---|---|---|
| 1 | **No push access** for this stage (connector `aresmaeily2` is pull-only) | Either install the Hark GitHub App on account `aresmaeily` with this repo selected, or add `aresmaeily2` as collaborator (Write); or apply `EXEC-2026-12-11.patch` yourself (commands in HANDOFF.md) | T-0V-05/06/07, draft PR |
| 2 | Installer artifact 14102072416 **expires 2026-12-14 09:42 Tehran** | Download it from run 43565027016 before expiry if you want the 7a41563 build | owner-device test of baseline build |
| 3 | R-1/R-2 owner-device install/upgrade/rollback; signing | Run OWNER_WINDOWS_INSTALL_GUIDE_FA on your PC with a fresh exact-SHA artifact; decide on a code-signing certificate | T-OG-DEVICE |
| 4 | Branch ruleset on main | Settings → Rules: require test-backend, build-docker, windows-validation, build-installer; block force-push/deletion | T-OG-RULES |
| 5 | Vercel failing status | Disconnect vercel[bot] (recommended) or provide a staging host for the FastAPI monolith | T-OG-VERCEL |
| 6 | G2 / AI-2 real data | Record owner acceptance + D-A2-1..7 | T-OG-G2 |
| 7 | AI-MA LLM provider | Decide P-1..P-10; put the key in a secret manager | T-OG-PROV |
| 8 | Live market data (R-3/R-7) | Two-Key authorization + entitlement/terms | T-OG-LIVE |
| 9 | Scheduler / recurring AI-7 (OA-4) | Separate owner act on owner device | T-OG-SCHED |
