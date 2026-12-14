"""EXEC-2026-12-14 D-05 — client-side pacing that models the app's REAL rate limiter.

backend/app/core/rate_limiter.py enforces, per client IP and per 60 s window:
  * general   150 requests (every non-exempt path),
  * heavy      25 requests PER PATH (/api/fundamentals, /api/confluence, ...),
  * sensitive  15 requests PER PATH (/api/portfolio, /api/config, ...).
The 2026-12-11 sweep paced only the general bucket, so a clean-checkout rerun at
920dbc0 (2026-12-14) drew 22 x HTTP 429 on heavy paths (e2e 8/9). The limiter is
never disabled for E2E; instead browsing is paced like a human would, with the
SAME bucket rules read from the limiter module (margins below the hard limits).
Stdlib only; shared by e2e/test_tab_sweep.py and scripts/browser_sweep.py.
"""
from __future__ import annotations

import ast
import time
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
EXEMPT = ("/ws", "/static", "/docs", "/openapi", "/favicon", "/redoc", "/symbol")
# headroom left for the burst one tab can fire after the check
GENERAL_MAX, HEAVY_MAX, SENSITIVE_MAX = 110, 17, 9
WINDOW = 61.0


def _limiter_paths() -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Read heavy/sensitive prefixes from the limiter source so the model cannot drift."""
    src = (ROOT / "backend" / "app" / "core" / "rate_limiter.py").read_text(encoding="utf-8")
    found: dict[str, tuple[str, ...]] = {}
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in {"heavy_paths", "sensitive_paths"} and isinstance(node.value, ast.Tuple):
                found[node.targets[0].id] = tuple(e.value for e in node.value.elts if isinstance(e, ast.Constant))
    return found["heavy_paths"], found["sensitive_paths"]


class LimiterModel:
    def __init__(self) -> None:
        self.heavy, self.sensitive = _limiter_paths()
        self.buckets: dict[str, deque] = defaultdict(deque)

    def record_url(self, url: str) -> None:
        path = urlsplit(url).path
        if not path or path.startswith(EXEMPT):
            return
        now = time.monotonic()
        self.buckets["gen"].append(now)
        if path.startswith(self.heavy):
            self.buckets["heavy:" + path].append(now)
        if path.startswith(self.sensitive):
            self.buckets["sens:" + path].append(now)

    def _over(self) -> float:
        """Seconds to wait until every bucket is back under its margin (0 = go)."""
        now, wait = time.monotonic(), 0.0
        for key, q in self.buckets.items():
            while q and now - q[0] > WINDOW:
                q.popleft()
            cap = GENERAL_MAX if key == "gen" else HEAVY_MAX if key.startswith("heavy:") else SENSITIVE_MAX
            if len(q) >= cap:
                wait = max(wait, WINDOW - (now - q[len(q) - cap]) + 0.2)
        return wait

    def pace(self) -> float:
        slept = 0.0
        while (w := self._over()) > 0:
            time.sleep(min(w, 5.0))
            slept += min(w, 5.0)
        return slept

    def cooldown(self) -> None:
        """Start from empty server-side windows: earlier tests share the client IP."""
        time.sleep(WINDOW)
        self.buckets.clear()
