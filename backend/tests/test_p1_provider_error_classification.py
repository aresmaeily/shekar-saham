"""T-P1-F02 (EXEC-2026-12-17): provider failures carry a bounded, secret-free reason class.

Before: an unreachable tsetmc produced data_trust.error_code == "tsetmc: " (empty reason), and brsapi
errors embedded the raw httpx message (which can include the request URL and its key= query string).
After: a closed vocabulary (timeout | dns | connect | proxy | tls | http_4xx:<n> | http_5xx:<n> |
malformed_payload | empty_payload | circuit_open | error:<Class>), never the exception text. The trust
contract is unchanged: every failure falls back to mock_fallback, labelled synthetic, never live.
"""
from __future__ import annotations

import asyncio
import re

import httpx
import pytest

from app.core.config import build_data_trust_context, get_settings
from app.data import providers as P

VOCAB = re.compile(
    r"^(tsetmc|brsapi): (timeout|dns|connect|proxy|tls|http_4xx:\d{3}|http_5xx:\d{3}|http_other:\d{3}|"
    r"malformed_payload|empty_payload|circuit_open|no API key configured|error:[A-Za-z_]\w{0,40})( \(after 2 attempts\))?$"
)
FAKE_KEY = "zz" + "Q9" * 10  # obviously fake value; must never surface


def _req(url="https://cdn.tsetmc.com/api/x?key=" + FAKE_KEY):
    return httpx.Request("GET", url)


@pytest.mark.parametrize("exc,expected", [
    (httpx.ConnectTimeout("t", request=_req()), "timeout"),
    (httpx.ReadTimeout("t", request=_req()), "timeout"),
    (httpx.ConnectError("[Errno -2] Name or service not known", request=_req()), "dns"),
    (httpx.ConnectError("[Errno -3] Temporary failure in name resolution", request=_req()), "dns"),
    (httpx.ConnectError("", request=_req()), "connect"),                       # the empty-message case
    (httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED]", request=_req()), "tls"),
    (httpx.ProxyError("", request=_req()), "proxy"),
    (ValueError("Expecting value: line 1 column 1"), "malformed_payload"),
    (RuntimeError("boom " + FAKE_KEY), "error:RuntimeError"),
])
def test_classify_exceptions_bounded_and_secret_free(exc, expected):
    got = P.classify_provider_error(exc)
    assert got == expected
    assert FAKE_KEY not in got and "http" not in got.split(":")[0][4:]


def test_classify_http_status_classes():
    resp = httpx.Response(503, request=_req())
    err = httpx.HTTPStatusError("503 for url https://x/?key=" + FAKE_KEY, request=_req(), response=resp)
    assert P.classify_provider_error(err) == "http_5xx:503"
    assert P.classify_provider_error(status=404) == "http_4xx:404"
    assert P.classify_provider_error(malformed=True) == "malformed_payload"
    assert P.classify_provider_error(None) == "empty_payload"


class _Transport(httpx.AsyncBaseTransport):
    def __init__(self, mode: str):
        self.mode = mode

    async def handle_async_request(self, request):
        if self.mode == "connect":
            raise httpx.ConnectError("", request=request)
        if self.mode == "timeout":
            raise httpx.ReadTimeout("", request=request)
        if self.mode == "http500":
            return httpx.Response(500, request=request, text="err")
        if self.mode == "garbage":
            return httpx.Response(200, request=request, text="<html>maintenance</html>",
                                  headers={"content-type": "text/html"})
        raise AssertionError(self.mode)


def _run_with_transport(monkeypatch, source: str, mode: str, key: str = ""):
    real = httpx.AsyncClient

    def factory(*a, **kw):
        kw["transport"] = _Transport(mode)
        return real(*a, **kw)

    monkeypatch.setattr(P.httpx, "AsyncClient", factory)
    real_sleep = asyncio.sleep
    monkeypatch.setattr(P.asyncio, "sleep", lambda *_a, **_k: real_sleep(0))
    monkeypatch.setenv("DATA_SOURCE", source)
    if key:
        monkeypatch.setenv("BRSAPI_KEY", key)
    else:
        monkeypatch.delenv("BRSAPI_KEY", raising=False)
    get_settings.cache_clear()
    try:
        prov = P.MarketDataProvider()
        rows = asyncio.run(prov.fetch())
    finally:
        get_settings.cache_clear()
    return prov, rows


@pytest.mark.parametrize("mode,expected", [
    ("connect", "tsetmc: connect"),
    ("timeout", "tsetmc: timeout"),
    ("http500", "tsetmc: http_5xx:500"),
    ("garbage", "tsetmc: malformed_payload"),
])
def test_unreachable_or_bad_tsetmc_falls_back_with_reason(monkeypatch, mode, expected):
    prov, rows = _run_with_transport(monkeypatch, "tsetmc", mode)
    assert rows and prov.last_source == "mock_fallback"
    assert prov.last_error == expected and VOCAB.match(prov.last_error)
    ctx = build_data_trust_context(prov.last_source, timestamp=rows[0].updated_at.timestamp(),
                                   provider=prov.last_source, fallback_source="mock", error_code=prov.last_error)
    assert ctx["is_live"] is False and ctx["live_verified"] is False and ctx["trust_level"] == "synthetic"
    assert ctx["error_code"] == expected and expected in ctx["warning"]


@pytest.mark.parametrize("mode,expected", [
    ("connect", "brsapi: connect (after 2 attempts)"),
    ("http500", "brsapi: http_5xx:500 (after 2 attempts)"),
])
def test_brsapi_error_never_leaks_key(monkeypatch, mode, expected):
    prov, rows = _run_with_transport(monkeypatch, "brsapi", mode, key=FAKE_KEY)
    assert prov.last_source == "mock_fallback" and prov.last_error == expected
    assert FAKE_KEY not in prov.last_error


def test_auto_mode_keeps_both_reasons(monkeypatch):
    prov, rows = _run_with_transport(monkeypatch, "auto", "connect")
    assert prov.last_source == "mock_fallback"
    parts = prov.last_error.split("; ")
    assert parts[0] == "tsetmc: connect" and parts[1] == "brsapi: no API key configured", prov.last_error
    assert all(VOCAB.match(x) for x in parts)


def test_mock_mode_has_no_error(monkeypatch):
    monkeypatch.setenv("DATA_SOURCE", "mock")
    get_settings.cache_clear()
    prov = P.MarketDataProvider()
    rows = asyncio.run(prov.fetch())
    get_settings.cache_clear()
    assert rows and prov.last_source == "mock" and prov.last_error == ""
