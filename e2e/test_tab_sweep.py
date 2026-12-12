"""EXEC-2026-12-11 T-0V-05 — every product tab, real browser, desktop + mobile.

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
import time
from collections import deque
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# The app rate-limits 150 requests/min per client IP (backend/app/core/rate_limiter.py)
# and CI step W6 shares one server with W1-W5. A real user does not open 64 tab
# views in 40 s, so the sweep is paced to stay under this budget (Agent 6
# finding 2026-12-11: unpaced, the mobile pass drew 25 x HTTP 429). The limiter
# itself is never disabled for E2E.
RATE_BUDGET_PER_MIN = 110


def _pace(stamps: deque) -> None:
    while True:
        now = time.monotonic()
        while stamps and now - stamps[0] > 60:
            stamps.popleft()
        if len(stamps) < RATE_BUDGET_PER_MIN:
            return
        time.sleep(min(5.0, 60 - (now - stamps[0]) + 0.2))


TABS = list(dict.fromkeys(re.findall(r'data-tab="([a-z0-9_-]+)"', (ROOT / "frontend" / "index.html").read_text(encoding="utf-8"))))


_SHARED_STAMPS: deque = deque()  # one budget across both viewport runs (same client IP)


@pytest.mark.parametrize("width,height", [(1440, 900), (390, 844)])
def test_every_tab_opens_clean(base_url, browser, width, height):
    ctx = browser.new_context(base_url=base_url, viewport={"width": width, "height": height})
    page = ctx.new_page()
    console: list[str] = []
    errors: list[str] = []
    http: list[str] = []
    page.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: http.append(f"{r.status} {r.url}") if r.status >= 400 and "favicon" not in r.url else None)
    stamps: deque = _SHARED_STAMPS
    page.on("request", lambda r: stamps.append(time.monotonic()))
    try:
        page.goto("/")
        page.wait_for_selector(".panel.active", timeout=20000)
        problems: list[str] = []
        for tab in TABS:
            _pace(stamps)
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
