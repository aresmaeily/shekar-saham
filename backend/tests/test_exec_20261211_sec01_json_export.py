"""EXEC-2026-12-11 SEC-01 — orjson removal: dependency pin + export behavior."""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path

import pytest

from app.core.json_export import dumps_bytes

ROOT = Path(__file__).resolve().parents[2]


def test_orjson_not_a_dependency_or_import():
    req = (ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8")
    assert not any(l.strip().startswith("orjson") for l in req.splitlines())
    for p in (ROOT / "backend" / "app").rglob("*.py"):
        assert "import orjson" not in p.read_text(encoding="utf-8"), p


def test_compact_utf8_and_round_trip():
    payload = {"symbol": "فملی", "n": [1, 2.5, None, True], "nested": {"k": "v"}}
    out = dumps_bytes(payload)
    assert out == json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    assert "فملی".encode("utf-8") in out
    assert json.loads(out) == payload


def test_non_finite_floats_become_null_like_orjson():
    out = json.loads(dumps_bytes({"a": math.nan, "b": [math.inf, -math.inf], "c": 1.0}))
    assert out == {"a": None, "b": [None, None], "c": 1.0}


def test_datetime_iso_and_unknown_types_fail_closed():
    assert json.loads(dumps_bytes({"t": dt.datetime(2026, 12, 11, 8, 0)})) == {"t": "2026-12-11T08:00:00"}
    with pytest.raises(TypeError):
        dumps_bytes({"x": object()})


def test_deep_nesting_is_safe():
    deep = cur = []
    for _ in range(200):
        nxt: list = []
        cur.append(nxt)
        cur = nxt
    assert dumps_bytes(deep).startswith(b"[[[")
