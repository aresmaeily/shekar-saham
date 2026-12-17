"""P1 deep verification (EXEC-2026-12-16) — real-browser vertical slice.

Journey: launch -> symbol selection -> explicitly labelled SYNTHETIC/PAPER (mock) market data ->
deterministic measurement, with source identity, provenance, freshness, session, trust-label and
API/UI consistency assertions. Run against an app started with DATA_SOURCE=mock (the only data
class authorised before the Two-Key live-source decision). This suite never proves live-data
acceptance: every assertion below REQUIRES is_live=false / live_verified=false.
"""
from __future__ import annotations

import json
import re
import urllib.error

import pytest

from conftest import loopback_open, page_errors

# Not-live synthetic family: DATA_SOURCE=mock gives "mock"; the product default (auto) with an unreachable or
# unconfigured live source gives "mock_fallback" (Windows CI 3ffd390, run 49888399113). Both are generated data.
MOCK_FAMILY = {"mock", "mock_fallback"}
# First paint can wait on the default (auto) source's network attempts and /full's trade-hot fetch on CI hosts;
# the assertions are about labels and values, not latency.
SLOW_MS = 60000
NOT_LIVE_LABEL = re.compile(r"(MOCK|SYNTHETIC|STALE|UNAVAILABLE|MIXED|NOT LIVE|UNVERIFIED)")


def _get(base_url: str, path: str):
    with loopback_open(base_url + path, timeout=15) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def _get_status(base_url: str, path: str) -> int:
    try:
        with loopback_open(base_url + path, timeout=15) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code


@pytest.fixture(scope="module")
def launch(base_url):
    st, health = _get(base_url, "/api/health")
    assert st == 200 and health["ok"] is True
    return health


@pytest.fixture(scope="module")
def chosen(base_url, launch):
    st, wl = _get(base_url, "/api/watchlist")
    assert st == 200 and wl, "mock watchlist must not be empty"
    return wl[0]


# ---- 1. launch: source identity, provenance, freshness, trust ---------------------------------
def test_P1_launch_source_identity_and_provenance(launch):
    dt = launch["data_trust"]
    assert dt["source"] in MOCK_FAMILY and dt["provider"] == dt["source"] and dt["fallback_source"] == "mock"
    assert dt["state"] in {"mock", "synthetic"} and dt["trust_level"] == "synthetic"
    assert dt["is_live"] is False and dt["live_verified"] is False and dt["is_generated"] is True
    assert dt["warning"] and "not validated live" in dt["warning"]
    if dt["source"] == "mock_fallback":  # T-P1-F02: a fallback always says why, in a bounded vocabulary
        assert dt["error_code"] and all(
            re.match(r"^(tsetmc|brsapi): [a-z_]+(:\d{3})?|^(tsetmc|brsapi): no API key configured|^(tsetmc|brsapi): error:\w+", part)
            for part in dt["error_code"].split("; ")), dt["error_code"]
        assert not dt["error_code"].endswith(": ")
    assert isinstance(dt["timestamp"], (int, float)) and isinstance(dt["checked_at"], (int, float))
    assert dt["timestamp"] <= dt["checked_at"] and dt["future_timestamp"] is False
    assert 0 <= dt["age_sec"] < dt["stale_after_sec"] and dt["stale"] is False
    assert launch["symbol_count"] > 0 and launch["trust_level"] == "synthetic"


def test_P1_market_session_is_tehran_and_consistent(launch):
    ms = launch.get("market_session")
    assert ms, "health must expose the inferred market session"
    assert ms["timezone"] == "Asia/Tehran" and re.match(r"^\d{4}-\d{2}-\d{2}$", ms["session_date"])
    assert ms["status"] in {"closed", "pre_open", "open", "post_close", "continuous"} or isinstance(ms["status"], str)
    assert (ms["is_open"] is True) == (ms["status"] not in {"closed", "pre_open", "post_close"})


def test_P1_dashboard_shows_not_live_trust_label(base_url, page):
    page.goto("/")
    page.wait_for_function("() => /(MOCK|SYNTHETIC|STALE|UNAVAILABLE|MIXED|NOT LIVE|UNVERIFIED|LIVE)/.test(document.querySelector('#trustText')?.textContent || '')", timeout=SLOW_MS)
    label = page.locator("#trustText").inner_text()
    assert NOT_LIVE_LABEL.search(label), label
    assert "LIVE" != label.strip()
    assert not page_errors(page)


# ---- 2. symbol selection + identity ------------------------------------------------------------
def test_P1_symbol_identity_consistent_across_endpoints(base_url, chosen):
    sym = chosen["symbol"]
    st, detail = _get(base_url, "/api/symbol/" + urllib_quote(sym))
    assert st == 200
    snap = detail.get("snapshot") or detail
    assert snap["l18"] == sym
    assert snap.get("l30") == chosen["name"]
    st, hits = _get(base_url, "/api/search?q=" + urllib_quote(sym) + "&limit=5")
    assert st == 200 and any((h.get("l18") or h.get("symbol")) == sym for h in hits), hits


def test_P1_symbol_payload_carries_trust_context(base_url, chosen):
    """A symbol-level price must never travel without its trust context (no fake-fresh)."""
    st, detail = _get(base_url, "/api/symbol/" + urllib_quote(chosen["symbol"]))
    dt = detail.get("data_trust")
    assert dt, "symbol payload has no data_trust"
    assert dt["is_live"] is False and dt["live_verified"] is False and dt["source"] in MOCK_FAMILY
    assert detail.get("trust_level") == "synthetic"


def test_P1_unknown_symbol_is_404_not_fabricated(base_url):
    assert _get_status(base_url, "/api/symbol/" + urllib_quote("نمادناموجود۹۹")) == 404


# ---- 3. deterministic measurement --------------------------------------------------------------
def test_P1_measurement_deterministic_for_same_snapshot(base_url, chosen):
    sym = urllib_quote(chosen["symbol"])
    for _ in range(3):  # a poll may land between calls; same snapshot => identical measurement
        _, h1 = _get(base_url, "/api/health")
        _, a = _get(base_url, "/api/symbol/" + sym)
        _, b = _get(base_url, "/api/symbol/" + sym)
        _, h2 = _get(base_url, "/api/health")
        if h1["last_fetch_ts"] == h2["last_fetch_ts"]:
            strip = lambda d: {k: v for k, v in d.items() if k not in {"data_trust", "checked_at"}}
            assert strip(a) == strip(b)
            return
    pytest.fail("snapshot changed on every attempt; determinism not observable")


# ---- 4. API / UI consistency on the standalone symbol page -------------------------------------
def test_P1_symbol_page_matches_api_and_is_trust_labelled(base_url, page, chosen):
    sym = chosen["symbol"]
    # compare the UI with the exact payload THIS page received (a separate API call can land after a
    # mock poll and see a newer snapshot — Windows CI 7cdd7ce run 49890437656)
    with page.expect_response(lambda r: "/api/symbol/" in r.url and r.url.split("?")[0].endswith("/full"),
                              timeout=SLOW_MS) as got:
        page.goto("/symbol/" + urllib_quote(sym))
    detail = got.value.json()
    page.wait_for_function("(s) => document.querySelector('#symTitle')?.textContent === s", arg=sym, timeout=SLOW_MS)
    snap = detail.get("snapshot") or detail
    assert detail.get("data_trust", {}).get("is_live") is False
    ui_price = page.locator("#hPrice").inner_text().strip()
    digits = re.sub(r"[^\d]", "", ui_price.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))
    assert digits and int(digits) == int(round(float(snap["pl"]))), (ui_price, snap["pl"])
    page.wait_for_function("() => /اعتماد: (MOCK|SYNTHETIC|STALE|UNAVAILABLE|MIXED|UNVERIFIED)/.test(document.querySelector('#symTrust')?.textContent || '')", timeout=SLOW_MS)
    label = page.locator("#symTrust").inner_text()
    assert NOT_LIVE_LABEL.search(label), label
    assert not page_errors(page)


def test_P1_unknown_symbol_page_labelled_unavailable(base_url, page):
    page.goto("/symbol/" + urllib_quote("نمادناموجود۹۹"))
    page.wait_for_function("() => /UNAVAILABLE/.test(document.querySelector('#symTrust')?.textContent || '')", timeout=SLOW_MS)
    assert page.locator("#hPrice").inner_text().strip() in {"—", ""}


# ---- 5. declared calendar: deterministic session answers ---------------------------------------
def test_P1_declared_calendar_session_state_deterministic(base_url):
    st, cals = _get(base_url, "/api/v10/dataquality/calendars")
    assert st == 200
    items = cals.get("calendars") if isinstance(cals, dict) else cals
    assert items, cals
    cid = items[0].get("calendar_id") or items[0].get("id")
    q = f"/api/v10/dataquality/calendars/{urllib_quote(cid)}/session-state?as_of_utc=2026-12-18T08:00:00Z"
    s1, a = _get(base_url, q)
    s2, b = _get(base_url, q)
    assert s1 == s2 == 200
    a.pop("trust_envelope", None); b.pop("trust_envelope", None)  # carries checked_at (time of the request)
    assert a == b


def urllib_quote(s: str) -> str:
    from urllib.parse import quote
    return quote(s, safe="")
