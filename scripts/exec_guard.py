#!/usr/bin/env python3
"""EXEC-2026-12-11 — deterministic lifecycle guard (the "thin Governor / Policy Gate"
for engineering changes). Invoked by the git hooks in ``.githooks/`` and usable
by any agent runtime as a pre-/post-step command. Stdlib only.

Sub-commands (exit 0 = pass, 1 = refused, 2 = usage/environment error):

  pre-commit   staged-change checks: protected paths, credential material,
               governance-gate defaults, immutable paths, pyflakes on staged .py
  pre-push     ref checks read from stdin (git pre-push protocol): no writes to
               main or release/web-rc1 (PR #2 is preserved), no non-fast-forward
  handoff      termination guard: docs/execution/EXECUTION_STATE.json must exist,
               parse, name every non-terminal task's next_action and record a
               resume point; refuses "complete" while unblocked tasks remain
  gates        verify the committed gate defaults are still closed

It never opens a gate, never contacts the network, never prints a secret value
(only the path and the rule that matched).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_VERSION = "EXEC-GUARD-1.1.0 (2026-12-11, Agent 6 G1-G7 fixes)"

PROTECTED_REFS = {"refs/heads/main", "refs/heads/release/web-rc1"}
PROTECTED_PATH_PATTERNS = [
    re.compile(r"(^|/)\.env($|\.(?!(example|sample|template)$))"),
    re.compile(r"\.(pem|key|p12|pfx|jks|keystore)$", re.I),
    re.compile(r"(^|/)data/.*\.(db|sqlite3?|db-wal|db-shm|sqlite3-wal|sqlite3-shm)$"),
    re.compile(r"(^|/)data/backups/"),
    re.compile(r"(^|/)data/market_cache\.json$"),
]
# Imported / owner-sourced material that must not change without a recorded migration decision.
IMMUTABLE_PREFIXES = ("docs/governance/amendment_sources_2026-10-02/",)
SECRET_RULES = [
    ("private-key-block", re.compile(r"-{5}BEGIN (RSA |EC |OPENSSH |DSA |ENCRYPTED |)PRIVATE KEY-{5}")),
    ("pgp-private-key", re.compile(r"-{5}BEGIN PGP PRIVATE KEY BLOCK-{5}")),  # quantifier form: this file never matches itself
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("github-token", re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b")),
    ("github-fine-grained", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{60,}\b")),
    ("openai-key", re.compile(r"\bsk-(proj-)?[A-Za-z0-9_-]{32,}\b")),
    ("anthropic-key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{32,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{20,}\b")),
    ("telegram-bot-token", re.compile(r"\b\d{8,10}:AA[0-9A-Za-z_-]{33}\b")),
]
GATE_PINS = [
    ("backend/app/core/config.py", re.compile(r'ai2_enabled\s*:\s*bool\s*=\s*_env_bool\(\s*"AI2_ENABLED"\s*,\s*"0"\s*\)')),
    ("backend/app/core/config.py", re.compile(r'"SCHEDULER_ENABLED"\s*,\s*"0"')),
]


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def _staged() -> list[str]:
    out = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
    return [l for l in out.splitlines() if l]


def check_paths(paths: list[str]) -> list[str]:
    problems = []
    for p in paths:
        for rx in PROTECTED_PATH_PATTERNS:
            if rx.search(p):
                problems.append(f"protected path staged: {p} (rule {rx.pattern})")
        if p.startswith(IMMUTABLE_PREFIXES):
            problems.append(f"immutable owner source modified without a recorded migration decision: {p}")
    return problems


def scan_text_for_secrets(name: str, text: str) -> list[str]:
    hits = []
    for rule, rx in SECRET_RULES:
        if rx.search(text):
            hits.append(f"credential material ({rule}) in {name} — value withheld")
    return hits


def _read_at(rel: str, source: str) -> str | None:
    """source: "worktree", "index" (staged content) or a commit SHA (pushed content)."""
    if source == "worktree":
        f = ROOT / rel
        return f.read_text(encoding="utf-8") if f.exists() else None
    spec = f":{rel}" if source == "index" else f"{source}:{rel}"
    r = subprocess.run(["git", "show", spec], cwd=ROOT, capture_output=True)
    return r.stdout.decode("utf-8", errors="replace") if r.returncode == 0 else None


def check_gates(source: str = "worktree") -> list[str]:
    """Agent 6 finding G1/G2 (2026-12-11): pre-commit must judge the STAGED
    content and pre-push the PUSHED commit — never the working tree."""
    problems = []
    for rel, rx in GATE_PINS:
        text = _read_at(rel, source)
        if text is None:
            problems.append(f"gate file missing in {source}: {rel}")
            continue
        if not rx.search(text):
            problems.append(f"gate default not closed / pin not found in {rel} ({source}): {rx.pattern}")
    return problems


def _added_lines(path: str) -> str:
    """Only lines this commit adds (G4: pre-existing test fixtures are not re-flagged)."""
    r = subprocess.run(["git", "diff", "--cached", "-U0", "--no-color", "--", path], cwd=ROOT, capture_output=True)
    out = r.stdout.decode("utf-8", errors="replace")
    return "\n".join(l[1:] for l in out.splitlines() if l.startswith("+") and not l.startswith("+++"))


def _pyflakes_messages(text: str, name: str) -> set[str] | None:
    try:
        from pyflakes.api import check  # type: ignore
        from pyflakes.reporter import Reporter  # type: ignore
    except Exception:
        return None
    import io

    out, err = io.StringIO(), io.StringIO()
    check(text, name, Reporter(out, err))
    # drop line:col so a message is compared by content, not position
    return {re.sub(r"^[^:]*:\d+:(\d+:)?\s*", "", m) for m in (out.getvalue() + err.getvalue()).splitlines() if m.strip()}


def cmd_pre_commit() -> int:
    paths = _staged()
    problems = check_paths(paths)
    for p in paths:
        # binary-safe (never crash on non-UTF-8 blobs); added lines only (G4)
        problems += scan_text_for_secrets(p, _added_lines(p))
    problems += check_gates("index")
    notes = []
    for p in (p for p in paths if p.endswith(".py")):
        staged = _read_at(p, "index") or ""
        new_msgs = _pyflakes_messages(staged, p)
        if new_msgs is None:
            notes.append("pyflakes not installed for this interpreter — lint skipped (set PYTHON to a venv with pyflakes); CI still lints")
            break
        old_msgs = _pyflakes_messages(_read_at(p, "HEAD") or "", p) or set()
        introduced = sorted(new_msgs - old_msgs)  # G3: only findings this commit introduces
        if introduced:
            problems.append(f"pyflakes (new findings) {p}: " + "; ".join(introduced))
    return _report("pre-commit", problems, {"staged_files": len(paths), "notes": notes})


def cmd_pre_push(stdin: str) -> int:
    problems = []
    for line in stdin.splitlines():
        parts = line.split()
        if len(parts) != 4:
            continue
        local_ref, local_sha, remote_ref, remote_sha = parts
        if remote_ref in PROTECTED_REFS:
            problems.append(f"push to protected ref {remote_ref} refused (main is owner-merge only; PR #2 head preserved)")
        if set(local_sha) == {"0"}:
            problems.append(f"branch deletion refused: {remote_ref}")
            continue
        if set(remote_sha) != {"0"}:
            known = subprocess.run(["git", "cat-file", "-e", f"{remote_sha}^{{commit}}"], cwd=ROOT, capture_output=True)
            if known.returncode != 0:
                problems.append(f"remote tip {remote_sha[:12]} of {remote_ref} is not available locally — fetch first; push refused until fast-forward can be proven")
            else:
                r = subprocess.run(["git", "merge-base", "--is-ancestor", remote_sha, local_sha], cwd=ROOT, capture_output=True)
                if r.returncode != 0:
                    problems.append(f"non-fast-forward push refused for {remote_ref} (no history rewrite)")
        problems += check_gates(local_sha)  # G2: judge the commit being pushed
    return _report("pre-push", problems, {})


TERMINAL = {"RUNTIME_VERIFIED", "OPERATIONALLY_VERIFIED", "REJECTED"}
ALLOWED = TERMINAL | {"NOT_STARTED", "IN_PROGRESS", "IMPLEMENTED", "TESTED", "INTEGRATION_VERIFIED", "OWNER_GATED", "BLOCKED"}


def validate_state(state: dict) -> list[str]:
    problems = []
    for key in ("repository", "branch", "base_sha", "head_sha", "resume_point", "tasks", "policy_version"):
        if key not in state:
            problems.append(f"EXECUTION_STATE missing key: {key}")
    tasks = state.get("tasks", [])
    ids = set()
    for t in tasks:
        tid = t.get("id")
        if not tid or tid in ids:
            problems.append(f"task id missing or duplicated: {tid}")
        ids.add(tid)
        st = t.get("status")
        if st not in ALLOWED:
            problems.append(f"{tid}: status {st!r} not in the allowed vocabulary")
        if st not in TERMINAL and not t.get("next_action"):
            problems.append(f"{tid}: non-terminal task without next_action")
        if st in {"OWNER_GATED", "BLOCKED"} and not t.get("blocker"):
            problems.append(f"{tid}: {st} without an exact blocker")
        if not t.get("owner_agent"):
            problems.append(f"{tid}: no owner_agent")
    open_unblocked = [t.get("id") for t in tasks if t.get("status") in {"NOT_STARTED", "IN_PROGRESS"}]
    if state.get("declared_complete") and open_unblocked:
        problems.append(f"declared_complete while unblocked tasks remain: {open_unblocked}")
    return problems


def cmd_handoff() -> int:
    f = ROOT / "docs" / "execution" / "EXECUTION_STATE.json"
    if not f.exists():
        return _report("handoff", ["docs/execution/EXECUTION_STATE.json missing — write a handoff before stopping"], {})
    try:
        state = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return _report("handoff", [f"EXECUTION_STATE.json invalid JSON: {e}"], {})
    problems = validate_state(state)
    if not (ROOT / "docs" / "execution" / "HANDOFF.md").exists():
        problems.append("docs/execution/HANDOFF.md missing")
    return _report("handoff", problems, {"tasks": len(state.get("tasks", []))})


def _report(name: str, problems: list[str], extra: dict) -> int:
    status = "REFUSED" if problems else "PASS"
    print(json.dumps({"guard": name, "policy_version": POLICY_VERSION, "status": status, **extra, "problems": problems}, ensure_ascii=False, indent=1))
    return 1 if problems else 0


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "pre-commit":
        return cmd_pre_commit()
    if cmd == "pre-push":
        return cmd_pre_push(sys.stdin.read())
    if cmd == "handoff":
        return cmd_handoff()
    if cmd == "gates":
        return _report("gates", check_gates(), {})
    print(f"unknown sub-command {cmd!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
