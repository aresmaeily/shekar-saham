#!/usr/bin/env python3
"""EXEC-2026-12-11 / T-0V-05 — real-browser sweep of every product tab.

Opens every ``data-tab`` declared in ``frontend/index.html`` in a real headless
Chromium against a RUNNING app, at desktop / tablet / mobile widths, and records
per tab: active panel id, console errors, uncaught page errors, failed HTTP
requests (status >= 400 or network failure), horizontal overflow, and a
screenshot. Writes ``sweep.json`` + PNGs to ``--out``.

Never fabricates: if the app is unreachable it exits 2 with a reason.
Gates are not touched — the sweep is read-only GET navigation.

Usage:
    RADAR_E2E_BASE_URL=http://127.0.0.1:8000 python scripts/browser_sweep.py --out evidence/sweep
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.request
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RATE_BUDGET_PER_MIN = 110  # app limiter: 150/min per IP — stay below it like a human would


def pace(stamps: deque) -> None:
    while True:
        now = time.monotonic()
        while stamps and now - stamps[0] > 60:
            stamps.popleft()
        if len(stamps) < RATE_BUDGET_PER_MIN:
            return
        time.sleep(min(5.0, 60 - (now - stamps[0]) + 0.2))


VIEWPORTS = {"desktop": (1440, 900), "tablet": (768, 1024), "mobile": (390, 844)}


def tabs_from_index() -> list[str]:
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    seen: list[str] = []
    for t in re.findall(r'data-tab="([a-z0-9_-]+)"', html):
        if t not in seen:
            seen.append(t)
    return seen


def reachable(base: str) -> bool:
    # Loopback probe must not be routed through an ambient HTTP proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(base + "/api/health", timeout=5) as r:
            return r.status < 500
    except Exception:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("RADAR_E2E_BASE_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--out", default="evidence/sweep")
    ap.add_argument("--viewports", default="desktop,mobile")
    ap.add_argument("--settle-ms", type=int, default=900)
    args = ap.parse_args()
    base = args.base.rstrip("/")
    if not reachable(base):
        print(f"app not reachable at {base} — refusing to fabricate a sweep", file=sys.stderr)
        return 2

    from playwright.sync_api import sync_playwright

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tabs = tabs_from_index()
    results: list[dict] = []
    stamps: deque = deque()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-proxy-server"])
        for vp_name in args.viewports.split(","):
            w, h = VIEWPORTS[vp_name]
            ctx = browser.new_context(base_url=base, viewport={"width": w, "height": h}, locale="fa-IR")
            page = ctx.new_page()
            buf: dict[str, list] = {"console": [], "page": [], "net": []}
            page.on("console", lambda m: buf["console"].append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: buf["page"].append(str(e)))
            page.on("response", lambda r: buf["net"].append(f"{r.status} {r.url}") if r.status >= 400 else None)
            page.on("requestfailed", lambda r: buf["net"].append(f"FAILED {r.url} {r.failure}"))
            page.on("request", lambda r: stamps.append(time.monotonic()))
            page.goto("/")
            page.wait_for_selector(".panel.active", timeout=20000)
            for tab in tabs:
                pace(stamps)
                for k in buf:
                    buf[k].clear()
                t0 = time.perf_counter()
                page.evaluate("t => { location.hash = '#/' + t; }", tab)
                try:
                    page.wait_for_selector(f"#tab-{tab}.active", timeout=8000)
                    opened = True
                except Exception:
                    opened = False
                page.wait_for_timeout(args.settle_ms)
                active = page.evaluate("() => document.querySelector('.panel.active')?.id || null")
                overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
                shot = out / f"{vp_name}_{tab}.png"
                page.screenshot(path=str(shot), full_page=False)
                results.append({
                    "viewport": vp_name, "tab": tab, "opened": opened, "active_panel": active,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000),
                    "console_errors": list(buf["console"]), "page_errors": list(buf["page"]),
                    "http_failures": [n for n in buf["net"] if "/favicon" not in n],
                    "horizontal_overflow_px": overflow,
                    "screenshot": shot.name,
                    "screenshot_sha256": hashlib.sha256(shot.read_bytes()).hexdigest(),
                })
            ctx.close()
        browser.close()
    summary = {
        "base": base, "tabs": len(tabs), "checks": len(results),
        "not_opened": [f"{r['viewport']}:{r['tab']}" for r in results if not r["opened"]],
        "with_console_errors": [f"{r['viewport']}:{r['tab']}" for r in results if r["console_errors"]],
        "with_page_errors": [f"{r['viewport']}:{r['tab']}" for r in results if r["page_errors"]],
        "with_http_failures": [f"{r['viewport']}:{r['tab']}" for r in results if r["http_failures"]],
        "with_overflow": [f"{r['viewport']}:{r['tab']}" for r in results if r["horizontal_overflow_px"] > 1],
    }
    (out / "sweep.json").write_text(json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    bad = any(summary[k] for k in ("not_opened", "with_console_errors", "with_page_errors"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
