"""EXEC-2026-12-11 — static regression pins for defects found by the real-browser
tab sweep at main 7a41563968dc5ac5d57f5f3d7ac3a674e735ee58 (Agent 6 finding,
Agent 5 fix). The behavioral proof lives in e2e/test_tab_sweep.py (real
browser); these pins keep the root causes from coming back in CI jobs that
have no browser.

D-01 inline event handlers refused by CSP script-src 'self'
D-02 forex chart polled the TSE-only /api/symbol/{s}/full endpoint (404 / 10 s)
D-03 horizontal page overflow at 390/768 px (non-wrapping .seg, 960px tables)
D-04 E2E reachability probe routed loopback through an ambient proxy (silent SKIP)
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
INLINE_HANDLER = re.compile(r"""\son[a-z]+\s*=\s*["'\\]""", re.IGNORECASE)


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _first_party_frontend_files():
    for p in FRONTEND.rglob("*"):
        if p.suffix not in {".html", ".js"} or "vendor" in p.parts:
            continue
        yield p


def test_csp_still_forbids_inline_scripts():
    sec = _read(ROOT / "backend" / "app" / "core" / "security.py")
    m = re.search(r'"script-src ([^;]*);', sec)
    assert m, "script-src directive not found"
    assert "'unsafe-inline'" not in m.group(1), "D-01 must be fixed in the markup, never by relaxing the CSP"


def test_no_inline_event_handlers_in_first_party_frontend():
    offenders = []
    for p in _first_party_frontend_files():
        for n, line in enumerate(_read(p).splitlines(), 1):
            if INLINE_HANDLER.search(line) and "addEventListener" not in line:
                offenders.append(f"{p.relative_to(ROOT)}:{n}: {line.strip()[:120]}")
    assert not offenders, "inline handlers are dead under CSP script-src 'self':\n" + "\n".join(offenders)


def test_csp_compliant_replacements_are_wired():
    main = _read(FRONTEND / "js" / "main.js")
    idx = _read(FRONTEND / "index.html")
    data = _read(FRONTEND / "js" / "tabs" / "data.js")
    sym = _read(FRONTEND / "symbol.html")
    assert 'id="btnExcellentReload"' in idx
    assert 'getElementById("btnExcellentReload")?.addEventListener("click"' in main
    assert "data-open-symbol" in data
    # no document-level capture listener swallowing clicks (Agent 6 note)
    assert "__radarOpenSymbolBound" not in data
    assert '<a class="btn ghost" id="btnBack" href="/">' in sym


def test_forex_chart_never_polls_tse_snapshot_endpoint():
    tv = _read(FRONTEND / "js" / "modules" / "render" / "tradingview_excellent.js")
    fx = _read(FRONTEND / "js" / "modules" / "forex.js")
    assert "this.realtimeEnabled = true;" in tv
    assert "this.realtimeEnabled === false" in tv
    assert "if (!resp.ok) return;" in tv
    assert "clearInterval(this._realtimeTimer)" in tv
    assert "forexChart.realtimeEnabled = false;" in fx
    # the flag is set right after construction, before init() starts the poll
    assert fx.index("forexChart.realtimeEnabled = false;") < fx.index("await forexChart.init();")


def test_mobile_overflow_containment_rule_present():
    css = _read(FRONTEND / "css" / "app.css")
    block = css[css.index("EXEC-2026-12-11 D-03"):]
    block = block[: block.index("اسکرول‌بار و چاپ")]
    assert "@media (max-width: 768px)" in block
    assert ".seg { flex-wrap: wrap; max-width: 100%; }" in block
    assert ".panel > table, .panel *:not(.table-wrap) > table" in block
    assert "min-width: 0; max-width: 100%; overflow-x: auto;" in block


def test_e2e_probe_bypasses_ambient_proxy():
    conf = _read(ROOT / "e2e" / "conftest.py")
    smoke = _read(ROOT / "e2e" / "test_smoke.py")
    assert "ProxyHandler({})" in conf
    assert "urllib.request.urlopen(" not in conf
    assert "urllib.request.urlopen(" not in smoke
    assert "--no-proxy-server" in conf
    # the never-fabricate contract is unchanged: unreachable app => skip with reason
    assert "E2E never fabricates results against a missing server" in conf


def test_tab_sweep_covers_every_declared_tab():
    sweep = _read(ROOT / "e2e" / "test_tab_sweep.py")
    assert 're.findall(r\'data-tab="([a-z0-9_-]+)"\'' in sweep
    assert "(1440, 900)" in sweep and "(768, 1024)" in sweep and "(390, 844)" in sweep
    assert "overflow > 1" in sweep
    # COUNTER-PIN (EXEC-2026-12-14 D-05): the 2026-12-11 pin required the general-bucket-only
    # pacer (RATE_BUDGET_PER_MIN = 110 / _pace(stamps)); a clean-checkout rerun at 920dbc0 drew
    # 22 x HTTP 429 on HEAVY per-path buckets (e2e 8/9). Pacing now models every limiter bucket
    # (e2e/rate_pacing.py, prefixes read from rate_limiter.py); the limiter is never disabled.
    assert "_MODEL.pace()" in sweep and "_MODEL.record_url(r.url)" in sweep and "_MODEL.cooldown()" in sweep
    assert "RATE_LIMIT_ENABLED" not in sweep
    pacing = _read(ROOT / "e2e" / "rate_pacing.py")
    assert "heavy_paths" in pacing and "sensitive_paths" in pacing and "RATE_LIMIT_ENABLED" not in pacing
    tool = _read(ROOT / "scripts" / "browser_sweep.py")
    assert 'default="desktop,tablet,mobile"' in tool and '"with_http_failures", "with_overflow"' in tool


def test_D05_pacing_model_matches_real_limiter():
    import importlib.util
    spec = importlib.util.spec_from_file_location("rate_pacing", ROOT / "e2e" / "rate_pacing.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)  # type: ignore[union-attr]
    heavy, sensitive = m._limiter_paths()
    assert "/api/fundamentals" in heavy and "/api/confluence" in heavy and "/api/portfolio" in sensitive
    assert m.HEAVY_MAX < 25 and m.SENSITIVE_MAX < 15 and m.GENERAL_MAX < 150
    lm = m.LimiterModel()
    for _ in range(m.HEAVY_MAX):
        lm.record_url("http://127.0.0.1:8000/api/fundamentals?limit=120")
    lm.record_url("http://127.0.0.1:8000/static/app.css")  # exempt, not counted
    assert len(lm.buckets["heavy:/api/fundamentals"]) == m.HEAVY_MAX and len(lm.buckets["gen"]) == m.HEAVY_MAX
    assert lm._over() > 0  # the next tab must wait


def test_row_handlers_ignore_link_clicks():
    """The ↗ link needs no stopPropagation because row handlers skip anchors/buttons."""
    js = "\n".join(p.read_text(encoding="utf-8") for p in (FRONTEND / "js").rglob("*.js") if "vendor" not in p.parts)
    assert re.search(r"closest\(\s*[\"'][^\"']*\ba\b[^\"']*[\"']\s*\)", js), "expected a row-click guard that ignores <a>"
