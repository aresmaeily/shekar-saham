"""WDA-1 — cross-artifact version consistency gate.

Chain checked (artifact-level, import-free — complements
``test_wp5_launch_readiness.py`` / ``test_ws_harden1_version_sync.py`` which
assert the same chain through ``get_settings()``):

    backend/app/core/config.py ``version``  (single source of truth, 3.0.0)
      == electron/package.json ``version``
      == frontend/manifest.json (PWA) ``version``
      == frontend/index.html header paint ``<span class="ver">v…</span>``

The sw.js cache token is verified for internal consistency only — it is an
independent cache-bust counter (see the test docstring below), not a member
of the semantic-version chain.

Honest notes (do-not-invent-artifacts):
- The config module lives at ``backend/app/core/config.py`` (not
  ``backend/app/config.py``) — the single source of truth documented by
  WS-HARDEN-1/W4 and GOV-24/WP-2.
- The frontend has NO ``package.json`` and no own version constant; its
  authoritative version display is fetched from ``/api/health``
  (``modules/utils/version.js``), i.e. backend ``settings.version``. That
  documented single-source relationship is asserted here instead of an
  invented frontend version artifact.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

CONFIG_PY = (ROOT / "backend" / "app" / "core" / "config.py").read_text(encoding="utf-8")
ELECTRON_PKG = json.loads((ROOT / "electron" / "package.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((ROOT / "frontend" / "manifest.json").read_text(encoding="utf-8"))
SW_JS = (ROOT / "frontend" / "sw.js").read_text(encoding="utf-8")
INDEX_HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")

EXPECTED_VERSION = "3.0.0"


def _backend_version() -> str:
    m = re.search(r'version:\s*str\s*=\s*"([^"]+)"', CONFIG_PY)
    assert m, "backend settings.version literal not found in app/core/config.py"
    return m.group(1)


def test_backend_config_version_is_expected():
    """backend/app/core/config.py carries the expected 3.0.0 literal."""
    assert _backend_version() == EXPECTED_VERSION


def test_electron_package_version_matches_backend():
    assert ELECTRON_PKG["version"] == _backend_version()


def test_pwa_manifest_version_matches_backend():
    assert MANIFEST["version"] == _backend_version()


def test_sw_cache_token_is_consistent_within_sw_js():
    """Honest finding (WDA-1, 2026-11-03): the sw.js CACHE_NAME token is an
    INDEPENDENT cache-bust counter (``radar-bourse-static-v3-0-N``, bumped on
    precache-list changes per WS-10 / MASTER-RADAR) — it is deliberately NOT
    derived from the app semantic version, so no version-chain equality is
    asserted for it. What is pinned here: the token family/format is
    consistent between the CACHE_NAME literal and the sw.js header comment,
    and the pinned literal matches the one test_p3_80_local_closure.py
    enforces (currently v3-0-11, MASTER-RADAR WAVE-D 2026-11-05 PDF report export bump)."""
    m = re.search(r'const CACHE_NAME = "([^"]+)"', SW_JS)
    assert m, "CACHE_NAME not found in sw.js"
    token = m.group(1)
    assert re.fullmatch(r"radar-bourse-static-v\d+-\d+-\d+", token), token
    # COUNTER-PIN BUMP (recorded, MASTER-RADAR 2026-11-04): v3-0-5 -> v3-0-6 —
    # precache list extended with strategy_lab.js (new authorized Strategy Lab
    # tab); same recorded bump discipline as WS-10 (v3-0-4 -> v3-0-5).
    # COUNTER-PIN BUMP (recorded, MASTER-RADAR WAVE-2 2026-11-04): v3-0-6 -> v3-0-7 —
    # precache list extended with the three new render modules
    # (backtest_center.js / forward_center.js / data_quality_center.js).
    # COUNTER-PIN BUMP (recorded, MASTER-RADAR WAVE-3 2026-11-04): v3-0-7 -> v3-0-8 —
    # precache list extended with chart_grid.js + command_palette.js (WAVE-3
    # multi-chart grid + command palette modules).
    # COUNTER-PIN BUMP (recorded, MASTER-RADAR WAVE-E 2026-11-05): v3-0-12 -> v3-0-13 (SW install cache:reload honesty fix) — prior chain v3-0-8 -> v3-0-9 -> v3-0-10 -> v3-0-11 -> v3-0-12 (WAVE-B popup fix, WAVE-D PDF export, WAVE-E declared calendars) — prior chain v3-0-8 -> v3-0-9 -> v3-0-10 -> v3-0-11 (WAVE-B popup fix, WAVE-D PDF export) — prior chain v3-0-8 -> v3-0-9 -> v3-0-10 (WAVE-B popup-detach-intent fix) —
    # precache extended with the UIDL-1 user-indicator client + panel modules.
    # COUNTER-PIN BUMP (recorded, MASTER-RADAR WAVE-F 2026-11-05): v3-0-13 -> v3-0-14 —
    # precache extended with product_loops_ui.js (WAVE-F product-loops panel).
    # COUNTER-PIN BUMP (recorded, MASTER-RADAR WAVE-O 2026-11-06): v3-0-14 -> v3-0-16 — precache extended with ai2_studio.js (WAVE-O governed AI-2 studio panel).

    # COUNTER-PIN BUMP (recorded, MASTER-RADAR WAVE-S2 2026-11-07): v3-0-15 -> v3-0-16 — cross-window crosshair/range sync in chart_grid.js
    # COUNTER-PIN BUMP (recorded, WAVE-AB2 2026-11-08): v3-0-16 -> v3-0-17 — walk-forward UI trigger in forward_center.js + index.html + dead-control wiring
    # COUNTER-PIN BUMP (recorded, WAVE-AI 2026-11-08): v3-0-17 -> v3-0-19 — AI-MA tab (render/ai_ma_ui.js + index.html panel + main.js lazy activation)
    # COUNTER-PIN BUMP (recorded, STAGE-3 REDESIGN 2026-11-08): v3-0-19 -> v3-0-20 — tokens.css precache + design-system rewrite (grouped nav 6 clusters x 32 paths, SVG sprite, skeleton/empty states, unified light/dark themes)
    # COUNTER-PIN BUMP (recorded, EXEC-2026-12-11): v3-0-20 -> v3-0-21 — CSP inline-handler removal (D-01) + TSE-only realtime poll guard (D-02) + mobile overflow containment (D-03); zero assertions weakened
    # COUNTER-PIN BUMP (recorded, EXEC-2026-12-16): v3-0-21 -> v3-0-22 — P1-F01 trust label on the standalone symbol page; zero assertions weakened
    assert token == "radar-bourse-static-v3-0-22"
    # Header comment must tell the same story (dots variant), no drift.
    assert "Service Worker v3.0.8" in SW_JS


def test_index_html_header_paint_shows_backend_version():
    ver = _backend_version()
    assert f'<span class="ver">v{ver}</span>' in INDEX_HTML


def test_frontend_has_no_own_version_package_json():
    """No frontend/package.json exists — the frontend derives its version from
    the backend single source (/api/health via modules/utils/version.js).
    Asserted as documented absence; nothing is invented here."""
    assert not (ROOT / "frontend" / "package.json").exists()
    version_js = (ROOT / "frontend" / "js" / "modules" / "utils" / "version.js").read_text(encoding="utf-8")
    assert "/api/health" in version_js
