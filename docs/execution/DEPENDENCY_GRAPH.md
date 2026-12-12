# DEPENDENCY GRAPH — EXEC-2026-12-11

Canonical order (directive §7): P0-C → P0-V → P1 → P2 → P3 → G2 → P4/P5/P6 → AI-1 → AI-2 → AI-MA → AI-3 → AI-4 → AI-5 → AI-6 → AI-7.

```
T-0C-01..05 ─┬─> T-0V-01..04 ─> T-FIX-D01..D04, T-SEC-01 ─> T-E2E-01
             │                                   │
             └─> T-0C-06 (traceability) ─────────┤
                                                 v
                    T-OG-PUSH ─> T-0V-07 (exact-SHA CI) ─> T-0V-05 docker / T-0V-06 windows+installer
                                                 │
                                                 v
                    T-P1..AI7 (per phase, in canonical order)
                    G2 / AI-2 real data ── blocked by T-OG-G2
                    AI-MA LLM ──────────── blocked by T-OG-PROV
                    live sources ───────── blocked by T-OG-LIVE (Two-Key)
                    scheduler/AI-7 ─────── blocked by T-OG-SCHED
                    device install ─────── blocked by T-OG-DEVICE
```
