# OWNER DECISION RECORD (EXEC-2026-12-17)

Every gate below stays CLOSED until the owner's decision is recorded here (date, decision, reference).
Engineering never records a decision on the owner's behalf. Status vocabulary: OWNER-GATED = no decision yet.

| # | Decision | Status | What engineering has prepared | Gate kept closed until recorded |
|---|---|---|---|---|
| OD-1 | Canonical repository: `aresmaeily/shekar-saham`; role of `Hhh1370/radar-bourse` (unrelated history) | OWNER-GATED | EXECUTION_STATE.repository_identity | no writes outside shekar-saham |
| OD-2 | Merge of PR #3 into main | OWNER-GATED | Draft PR #3; exact-SHA CI; IND-QA rounds 5–11b | PR #3 stays DRAFT; no merge |
| OD-3 | Main-branch ruleset: require PR, `test-backend`, `build-docker`, `windows-validation`, `build-installer`, code-owner review (CODEOWNERS present since 1.5.2); block force-push and deletion | OWNER-GATED — **not active** (GitHub API 2026-12-16: `protected=false`, branch rules `[]`) | CI jobs and CODEOWNERS exist; without the ruleset the CI guard step is **advisory only** (IND-QA NEW-R6-04, NEW-R7-01) | merge policy enforced only by process |
| OD-4 | Owner-device installer acceptance (fresh install, upgrade, rollback, uninstall, health, SmartScreen) | OWNER-GATED | INSTALLER_AUDIT_9210f62.md; OWNER_DEVICE_INSTALLER_TEST.md (Persian, 14-item checklist) | no Windows installation acceptance claimed |
| OD-5 | Code signing (keep unsigned / OV / EV / Azure Trusted Signing) and signing material | OWNER-GATED | options in OWNER_DEVICE_INSTALLER_TEST.md §signing | installer stays UNSIGNED |
| OD-6 | Vercel / staging architecture | OWNER-GATED | recommendation: disconnect the Vercel integration (FastAPI monolith, not a static site) unless a separate static deployment is intended; Vercel status `failure` on 9210f62 is non-gating | no owner-account change by engineering |
| OD-7 | G2 acceptance | OWNER-GATED | G2 evidence package (docs/active) — G2 NOT_PASSED, never self-approved | AI2_ENABLED=0 |
| OD-8 | AI-2 real-data authorization (D-A2-1..7) | OWNER-GATED (requires OD-7 first) | — | AI2_ENABLED=0; no real-data AI-2 |
| OD-9 | LLM provider + secret-manager provisioning (P-1..P-10) | OWNER-GATED | provider seam fail-closed | llm_provider=disabled |
| OD-10 | Live market-source authorization (R-3/R-7, Two-Key Rule) | OWNER-GATED | P1 vertical slice verified on SYNTHETIC/mock data only | live_data=disabled; trust SYNTHETIC_OR_PAPER; verified=False |
| OD-11 | Scheduler activation (OA-4) | OWNER-GATED | — | SCHEDULER_ENABLED=0 |
| OD-12 | Golden Set benchmark acceptance | OWNER-GATED | Golden Set report in product loops (paper) | no benchmark claimed accepted |
| OD-13 | Hark connector `aresmaeily2` (disconnect or keep) | OWNER-GATED | push access works through it since 2026-12-16 20:34 | — |
