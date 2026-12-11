"""EXEC-2026-12-11 SEC-01 — stdlib JSON bytes for report exports.

Replaces ``orjson.dumps`` in the three strategy-lab export endpoints after
pip-audit (2026-12-11) reported PYSEC-2026-4403 / -4405 / -4406 against orjson
3.11.9 with NO fixed release (3.13.0 still affected; -4406 is a ``dumps``
nested-array buffer overrun — i.e. the exact call this codebase made).

Contract kept from orjson's defaults (the json export never claimed
byte-identity across calls — see strategy_lab.export_backtest docstring):
  * UTF-8, non-ASCII emitted verbatim, compact separators;
  * NaN / +Inf / -Inf serialize as ``null`` (orjson behavior; never the invalid
    JSON tokens ``NaN``/``Infinity``);
  * date/datetime/time -> ISO-8601 string; dataclasses -> dict;
  * any other non-JSON type raises ``TypeError`` (fail-closed, like orjson).
"""
from __future__ import annotations

import dataclasses
import datetime as _dt
import json
import math
from typing import Any


def _sanitize(obj: Any) -> Any:
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k if isinstance(k, str) else str(k): _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize(v) for v in obj]
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return _sanitize(dataclasses.asdict(obj))
    return obj


def _default(obj: Any) -> Any:
    if isinstance(obj, (_dt.datetime, _dt.date, _dt.time)):
        return obj.isoformat()
    raise TypeError(f"Type is not JSON serializable: {type(obj).__name__}")


def dumps_bytes(payload: Any) -> bytes:
    return json.dumps(
        _sanitize(payload), ensure_ascii=False, separators=(",", ":"), allow_nan=False, default=_default
    ).encode("utf-8")
