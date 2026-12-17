# نقشه راه پلتفرم رادار بورس

## فاز ۱ — ✅
هسته شکار، پول داغ، بازی بازار، صنایع، API، داشبورد

## فاز ۲ — ✅
SQLite، تحرکات بزرگان، تابلو کستیک، پورتفو، هشدارها، تنظیمات UI

## فاز ۳ — ✅
صفحه نماد + نمودار، نقشه بازار، فیلترنویسی، بنیادی، پول داغ ریزمعاملات

## فاز ۴ — ✅
- [x] WebSocket پوش لحظه‌ای (`/ws/live`)
- [x] اعلان تلگرام / بله (+ dry-run)
- [x] بک‌تست سیگنال‌ها (تاریخچه / مصنوعی)
- [x] ماژول اختیار معامله (BS + استراتژی + ماشین‌حساب)

## توسعه بعدی (اختیاری)
- اتصال پایدار کدال و Trade Detail روی VPS ایران
- احراز هویت کاربران و اشتراک
- بک‌تست walk-forward و بهینه‌سازی پارامتر
- UI اختیار پیشرفته‌تر (زنجیره کامل بازار آپشن TSE)

## اجرا
```bash
cd radar-bourse
export DATA_SOURCE=auto
export NOTIFY_ENABLED=1
export TELEGRAM_BOT_TOKEN=...
export TELEGRAM_CHAT_ID=...
# یا BALE_BOT_TOKEN / BALE_CHAT_ID
./start.sh
```

- داشبورد: http://127.0.0.1:8000  
- نماد: http://127.0.0.1:8000/symbol?s=فملی  
- WS: ws://127.0.0.1:8000/ws/live  

---

## Currency addendum — 2026-12-11 (EXEC-2026-12-11; additive, the phase list above is preserved as written)

The ✅ marks above are the original product-phase summary, not requirement-level acceptance. Requirement-level status lives in:
- canonical roadmap: `docs/governance/amendment_sources_2026-10-02/02_EXECUTION_ROADMAP_CURRENT_2026-10-02.md` (P0-C → P0-V → P1 → P2 → P3 → G2 → P4/P5/P6 → AI-1 … AI-7);
- requirement / capability matrices: `MASTER_RADAR_REQUIREMENTS_MATRIX_2026-11-04.md`, `MASTER_RADAR_CAPABILITY_MATRIX_2026-11-04.md` (+ dated addenda), `MASTER_RADAR_WAVEAF_PARITY_AUDIT_2026-11-07.md`, `AI_RUNTIME_CONNECTIVITY_MATRIX_2026-11-02.md`;
- current execution state, per-task status and owner blockers: `docs/execution/TASK_REGISTRY.md`, `docs/execution/OWNER_BLOCKERS.md`, `docs/execution/HANDOFF.md`.

Delta recorded on 2026-12-11 (branch `exec/six-agent-2026-12-11`, base `7a41563`): real-browser sweep defects D-01 (CSP-refused inline handlers), D-02 (forex 404 polling), D-03 (mobile overflow), D-04 (E2E silently skipped behind a proxy) fixed with tests; SEC-01 orjson removed (unfixed advisories). Telegram/Bale notification in «فاز ۴» stays **disabled by governance** (external notifications are owner-gated); «احراز هویت کاربران» exists as single-user auth (`AUTH_REQUIRED` default 0), not multi-user subscription. No completion percentage is computed (OA-8).
