"""EXEC-2026-12-11 T-0V-05 — every product tab, real browser, desktop + tablet + mobile.

Real-browser regression for defects found on 2026-12-11 at main 7a41563 that the
static/mocked suites could not see:
  D-01 inline event handlers refused by the CSP (script-src 'self') on the
       final/hunt/portfolio/settings tabs (dead ↗ stopPropagation, dead reload);
  D-02 forex chart polling the TSE-only /api/symbol/XAUUSD/full → 404 every 10 s;
  D-03 horizontal page overflow up to 582 px at 390/768 px widths on 8 tabs.

Skips (never fabricates) when the app is not reachable — see conftest.py.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# Pacing models the REAL limiter (general 150/min + heavy 25/min/path + sensitive
# 15/min/path) — see e2e/rate_pacing.py (D-05, 2026-12-14). The limiter itself is
# never disabled for E2E.
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from rate_pacing import LimiterModel  # noqa: E402


TABS = list(dict.fromkeys(re.findall(r'data-tab="([a-z0-9_-]+)"', (ROOT / "frontend" / "index.html").read_text(encoding="utf-8"))))


_MODEL = LimiterModel()  # one model across all viewport runs (same client IP)
_COOLED = []


@pytest.mark.parametrize("width,height", [(1440, 900), (768, 1024), (390, 844)])
def test_every_tab_opens_clean(base_url, browser, width, height):
    ctx = browser.new_context(base_url=base_url, viewport={"width": width, "height": height})
    page = ctx.new_page()
    console: list[str] = []
    errors: list[str] = []
    http: list[str] = []
    page.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: http.append(f"{r.status} {r.url}") if r.status >= 400 and "favicon" not in r.url else None)
    if not _COOLED:  # smoke tests ran on the same IP just before
        _MODEL.cooldown(); _COOLED.append(1)
    page.on("request", lambda r: _MODEL.record_url(r.url))
    try:
        page.goto("/")
        page.wait_for_selector(".panel.active", timeout=20000)
        problems: list[str] = []
        for tab in TABS:
            _MODEL.pace()
            console.clear(); errors.clear(); http.clear()
            page.evaluate("t => { location.hash = '#/' + t; }", tab)
            page.wait_for_selector(f"#tab-{tab}.active", timeout=8000)
            page.wait_for_timeout(600)
            overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            if console or errors or http or overflow > 1:
                problems.append(f"{tab}: console={console[:2]} page={errors[:2]} http={http[:2]} overflow={overflow}")
        assert not problems, "\n".join(problems)
    finally:
        ctx.close()
