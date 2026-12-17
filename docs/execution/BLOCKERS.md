# BLOCKERS — all current blockers are owner-controlled or environmental (mirror of OWNER_BLOCKERS.md, EXEC-2026-12-17)

Nothing here is resolved by engineering. Each row: the exact decision, and the phases/tasks it blocks.

| # | Item | Exact owner decision / action | Blocks |
|---|---|---|---|
| 1 | ~~Repository write access~~ **RESOLVED 2026-12-16 20:34** (aresmaeily2 push=true; branch pushed; Draft PR #3) | none | — |
| 2 | **Canonical repository confirmation** | Confirm `aresmaeily/shekar-saham` is the canonical RADAR BOURSE repo and state the role of `Hhh1370/radar-bourse` (verified unrelated history; see EXECUTION_STATE.repository_identity) | any write to a repo other than shekar-saham (none planned) |
| 3 | **Installer artifact** — current artifact 17042872482 @279e53d94ce004d59248797688edfad48b776e0e (installer run 49892365911 / job 153756480880; sha256:0d6a2036e9a3541cd7a234889b364b43a3d25c4c2ad08dc28e9d1eda978862ab, 114,431,437 B, UNSIGNED, expires Fri 2027-01-15 20:07 UTC); history: 17026119806 @9210f62 (sha256:b560ae09a2acfd9457175cd4fa894f91ffeb5ef52f091ba99d9c287866ad918f, UNSIGNED, expires 2027-01-15 17:17 UTC); 14102072416 expired 2026-12-14 | download and test it (#4); a newer artifact will follow for the new head | owner-device test (#4) |
| 4 | **Owner-device install / upgrade / rollback / uninstall (R-1/R-2) + code signing** | Run OWNER_DEVICE_INSTALLER_TEST.md with artifact 17042872482 (or the newest one for the PR head); decide signing (OD-4/OD-5) | T-OG-DEVICE; Windows installation acceptance (never claimed without it) |
| 5 | **Branch protection (ruleset) on main** — verified NOT active 2026-12-16 (protected=false, rules []); still the only control that closes NEW-R7-01 (IND-QA r9–r11) | Settings → Rules: require PR, test-backend, build-docker, windows-validation, build-installer, code-owner review; block force-push and deletion (OD-3) | T-OG-RULES; until then the CI guard step is advisory (IND-QA NEW-R6-04/NEW-R7-01) |
| 6 | **Vercel** (status failure on 9210f62, non-gating) | Recommended: disconnect the Vercel integration unless a separate static deployment is intended; otherwise name the staging architecture (OD-6) | T-OG-VERCEL; release hygiene |
| 7 | **G2 acceptance + real-data AI-2** | Record owner acceptance of the G2 package AND decisions D-A2-1..7; AI2_ENABLED stays 0 until then. A G2 verdict file alone authorizes nothing | AI-2 real-data runs; AI-MA/AI-3..AI-7 real-data paths |
| 8 | **LLM provider + secret manager** | Decide P-1..P-10 (provider, terms, data policy, budget); provision the key in a secret manager (never in the repo) | AI-MA live specialists (T-OG-PROV); no purchase is made by engineering |
| 9 | **Live market sources (R-3/R-7, Two-Key)** | Two-Key authorization + entitlement/terms per source | P1 live slice beyond SYNTHETIC_OR_PAPER; AI-6 external intelligence; AI-1/AI-5 continuous monitoring (T-OG-LIVE) |
| 10 | **Scheduler activation (OA-4)** | Separate owner act on the owner device; SCHEDULER_ENABLED stays 0 | AI-5 proactive runs; AI-7 recurring audit (T-OG-SCHED) |

## Environmental (not product defects)
- No Docker daemon, no Windows host, no Android SDK in the execution sandbox → Docker/Windows/installer evidence comes only from CI on a pushed SHA.
- Chromium system libraries had to be installed in the sandbox on 2026-12-14 (`playwright install-deps chromium`); the first clean-checkout E2E attempt failed for that reason only (recorded, not a product defect).

Decision record: OWNER_DECISIONS.md (OD-1 … OD-13, incl. Golden Set acceptance OD-12).
