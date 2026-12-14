#!/usr/bin/env python3
"""EXEC lifecycle guard — the deterministic "thin Governor / Policy Gate" for
engineering changes. Invoked by the git hooks in ``.githooks/`` and usable by
any runtime as a pre-/post-step command. Stdlib only.

Sub-commands (exit 0 = pass, 1 = refused, 2 = usage/environment error):

  pre-commit   checks the change HEAD -> index (staged content): protected
               paths, immutable owner sources (any add/modify/delete/rename/
               type-change), credential material in added content (text AND
               binary blobs), closed governance gates (AST-pinned), pyflakes
               findings introduced by the change. Also run by pre-merge-commit.
  pre-push     reads git's pre-push protocol from stdin: refuses protected
               refs, deletion, non-fast-forward, unknown remote history and
               malformed lines; then runs the SAME change checks on EVERY
               commit in the pushed range (not only the tip), so --no-verify
               commits, merges and cherry-picks cannot carry material past it.
  handoff      termination guard over docs/execution/EXECUTION_STATE.json:
               schema/type validation, head_sha must be HEAD or an ancestor
               followed only by records-only commits, evidence required for
               every status at or above TESTED, gates block must stay closed.
  gates        verify the gate defaults in the working tree.

It never opens a gate, never contacts the network, and never prints a secret
value: every line it prints passes through ``redact()``.

v1.2.0 (2026-12-14) closes the independent-QA findings NEW-01..NEW-12 against
v1.1.0 (report: docs/execution/QA_GUARD_INDEPENDENT_2026-12-14.md).
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_VERSION = "EXEC-GUARD-1.2.0 (2026-12-14, independent-QA NEW-01..NEW-12 fixes)"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
ZERO = re.compile(r"^0+$")

PROTECTED_REFS = {"refs/heads/main", "refs/heads/master", "refs/heads/release/web-rc1"}
# case-insensitive (NEW-09); -journal / -wal / -shm for every sqlite family
PROTECTED_PATH_PATTERNS = [
    re.compile(r"(^|/)\.env($|\.(?!(example|sample|template)$))", re.I),
    re.compile(r"\.(pem|key|p12|pfx|jks|keystore)$", re.I),
    re.compile(r"(^|/)data/.*\.(db|sqlite|sqlite3)(-wal|-shm|-journal)?$", re.I),
    re.compile(r"(^|/)data/backups/", re.I),
    re.compile(r"(^|/)data/market_cache\.json$", re.I),
]
# Owner-sourced material: no add/modify/delete/rename/type-change without a recorded migration (NEW-05).
IMMUTABLE_PREFIXES = ("docs/governance/amendment_sources_2026-10-02/",)
_T = r"(?![0-9A-Za-z_-])"  # token end: no \b, so a key ending in '-' or '_' still matches (NEW-07)
_S = r"(?<![0-9A-Za-z_-])"
SECRET_RULES = [
    ("private-key-block", re.compile(r"-{5}BEGIN (RSA |EC |OPENSSH |DSA |ENCRYPTED |)PRIVATE KEY-{5}")),
    ("pgp-private-key", re.compile(r"-{5}BEGIN PGP PRIVATE KEY BLOCK-{5}")),  # quantifier form: never matches itself
    ("google-api-key", re.compile(_S + r"AIza[0-9A-Za-z_-]{35}" + _T)),
    ("github-token", re.compile(_S + r"(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}" + _T)),
    ("github-fine-grained", re.compile(_S + r"github_pat_[A-Za-z0-9_]{60,}" + _T)),
    ("anthropic-key", re.compile(_S + r"sk-ant-[A-Za-z0-9_-]{32,}" + _T)),
    ("openai-key", re.compile(_S + r"sk-(?!ant-)(proj-)?[A-Za-z0-9_-]{32,}" + _T)),
    ("aws-access-key", re.compile(_S + r"AKIA[0-9A-Z]{16}" + _T)),
    ("slack-token", re.compile(_S + r"xox[baprs]-[0-9A-Za-z-]{20,}" + _T)),
    ("telegram-bot-token", re.compile(_S + r"\d{8,10}:AA[0-9A-Za-z_-]{33}" + _T)),
]
# env templates: values must be placeholders; any long non-placeholder value under a secret-ish key is refused (G5 limit)
ENV_TEMPLATE = re.compile(r"(^|/)\.env\.(example|sample|template)$", re.I)
ENV_SECRET_KEY = re.compile(r"^\s*(export\s+)?([A-Z0-9_]*(KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWD|CREDENTIAL|AUTH)[A-Z0-9_]*)\s*=\s*(.*)$", re.I)
PLACEHOLDER = re.compile(r"^(|[\"']{2}|<[^>]*>|\$\{[^}]*\}|(your|change|replace|example|dummy|placeholder|xxx|todo|none|null|false|true|0|changeme)[\w.-]*)$", re.I)
TRUST_LABEL = re.compile(r"""data_trust_label["']?\s*[:=]\s*["'](?!SYNTHETIC_OR_PAPER["'])""")
CONFIG = "backend/app/core/config.py"
GATE_SETTINGS = {"ai2_enabled": ("AI2_ENABLED", "0"), "scheduler_enabled": ("SCHEDULER_ENABLED", "0")}
TERMINAL = {"RUNTIME_VERIFIED", "OPERATIONALLY_VERIFIED", "REJECTED"}
EVIDENCED = {"TESTED", "INTEGRATION_VERIFIED", "RUNTIME_VERIFIED", "OPERATIONALLY_VERIFIED"}
ALLOWED = TERMINAL | EVIDENCED | {"NOT_STARTED", "IN_PROGRESS", "IMPLEMENTED", "OWNER_GATED", "BLOCKED"}
CLOSED_GATES = {"AI2_ENABLED": "0", "SCHEDULER_ENABLED": "0", "verified": "False", "trust": "SYNTHETIC_OR_PAPER"}
RECORDS_ONLY = ("docs/execution/",)


def redact(text: str) -> str:
    """Last line of defence (NEW-04): no matched credential ever reaches stdout."""
    for _, rx in SECRET_RULES:
        text = rx.sub("[REDACTED]", text)
    return text


def _git(*args: str, binary: bool = False):
    r = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args[:3])} failed: {r.stderr.decode('utf-8', 'replace').strip()[:200]}")
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


def _has_head() -> bool:
    return subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=ROOT, capture_output=True).returncode == 0


def _changes(base: str, target: str) -> list[tuple[str, str, str | None]]:
    """[(status, path, old_path)] for base -> target ("index" = staged). NUL-separated (NEW-03:
    non-ASCII names are never quoted); renames detected so a rename-out of an owner file is seen."""
    args = ["diff", "--name-status", "-z", "-M", "--no-ext-diff"]
    args += ["--cached", base] if target == "index" else [base, target]
    parts = _git(*args).split("\0")
    out, i = [], 0
    while i < len(parts) and parts[i]:
        st = parts[i]
        if st[0] in "RC":
            out.append((st[0], parts[i + 2], parts[i + 1]))
            i += 3
        else:
            out.append((st[0], parts[i + 1], None))
            i += 2
    return out


def _blob(rev: str, path: str) -> bytes | None:
    spec = f":{path}" if rev == "index" else f"{rev}:{path}"
    r = subprocess.run(["git", "cat-file", "-p", spec], cwd=ROOT, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def _added_content(base: str, target: str, path: str) -> str:
    """Lines the change adds. Binary blobs (NUL bytes) and `-diff` files are scanned WHOLE
    (NEW-02); --text forces textual diff, so attributes cannot hide content."""
    new = _blob(target, path)
    if new is None:
        return ""
    if b"\0" in new:
        return new.decode("latin-1")
    args = ["diff", "-U0", "--no-color", "--text", "--no-ext-diff", "--no-textconv"]
    args += ["--cached", base] if target == "index" else [base, target]
    out = _git(*args, "--", path)
    return "\n".join(l[1:] for l in out.splitlines() if l.startswith("+") and not l.startswith("+++"))


def check_paths(changes) -> list[str]:
    problems = []
    for st, p, old in changes:
        for path in filter(None, (p, old)):
            if path.startswith(IMMUTABLE_PREFIXES):
                problems.append(f"immutable owner source changed (status {st}) without a recorded migration decision: {path}")
        if st == "D":
            continue
        for rx in PROTECTED_PATH_PATTERNS:
            if rx.search(p):
                problems.append(f"protected path in change: {p} (rule {rx.pattern})")
    return problems


def scan_text_for_secrets(name: str, text: str) -> list[str]:
    hits = [f"credential material ({rule}) in {name} — value withheld" for rule, rx in SECRET_RULES if rx.search(text)]
    if ENV_TEMPLATE.search(name):
        for line in text.splitlines():
            m = ENV_SECRET_KEY.match(line)
            if m:
                val = m.group(4).split(" #")[0].strip()
                if not PLACEHOLDER.match(val):
                    hits.append(f"non-placeholder value for {m.group(2)} in env template {name} — value withheld")
    return hits


def check_gate_source(text: str | None, where: str) -> list[str]:
    """AST pin (NEW-01): comments are invisible to the parser, and EVERY assignment to a gate
    name in the file counts — an extra override line or a commented-out pin cannot pass."""
    if text is None:
        return [f"gate file missing ({where}): {CONFIG}"]
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        return [f"gate file does not parse ({where}): {CONFIG} line {e.lineno}"]
    problems = []
    seen: dict[str, list[ast.AST]] = {k: [] for k in (*GATE_SETTINGS, "verified")}

    def target_names(node):
        tg = node.targets if isinstance(node, ast.Assign) else [node.target]
        for t in tg:
            for n in ast.walk(t):
                if isinstance(n, ast.Name):
                    yield n.id, node
                elif isinstance(n, ast.Attribute):
                    yield n.attr, node

    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            for name, n in target_names(node):
                if name in GATE_SETTINGS:
                    seen[name].append(n)
        elif isinstance(node, ast.NamedExpr) and node.target.id in seen:
            seen[node.target.id].append(node)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "setattr":
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and node.args[1].value in GATE_SETTINGS:
                seen[node.args[1].value].append(node)
    for name, (env, default) in GATE_SETTINGS.items():
        nodes = seen[name]
        if len(nodes) != 1:
            problems.append(f"gate {env}: expected exactly one assignment of {name}, found {len(nodes)} ({where})")
            continue
        v = getattr(nodes[0], "value", None)
        ok = (isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "_env_bool"
              and len(v.args) == 2 and all(isinstance(a, ast.Constant) for a in v.args)
              and [a.value for a in v.args] == [env, default] and not v.keywords)
        if not ok:
            problems.append(f"gate {env}: default not closed (must be _env_bool(\"{env}\", \"{default}\")) ({where})")
    fn = next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "build_data_trust_context"), None)
    if fn is None:
        problems.append(f"verified gate: build_data_trust_context not found ({where})")
    else:
        vs = [n for n in ast.walk(fn) if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr))
              and any(nm == "verified" for nm, _ in (target_names(n) if not isinstance(n, ast.NamedExpr) else [(n.target.id, n)]))]
        if len(vs) != 1 or not (isinstance(vs[0].value, ast.Constant) and vs[0].value.value is False):
            problems.append(f"verified gate: build_data_trust_context must assign verified = False exactly once ({where})")
    return problems


def _pyflakes(text: str, name: str) -> Counter | None:
    try:
        from pyflakes.api import check  # type: ignore
        from pyflakes.reporter import Reporter  # type: ignore
    except Exception:
        return None
    import io

    out, err = io.StringIO(), io.StringIO()
    check(text, name, Reporter(out, err))
    msgs = []
    for m in (out.getvalue() + err.getvalue()).splitlines():
        m = m.strip()
        if not m or m == "^":
            continue
        msgs.append(re.sub(r"^[^:]*:\d+:(\d+:)?\s*", "", m))
    return Counter(msgs)  # multiset (NEW-10): a second copy of an existing finding is new


def check_change(base: str, target: str, label: str, lint: bool) -> tuple[list[str], list[str]]:
    changes = _changes(base, target)
    problems, notes = check_paths(changes), []
    for st, p, _ in changes:
        if st == "D":
            continue
        added = _added_content(base, target, p)
        problems += scan_text_for_secrets(p, added)
        if p.endswith(".py") and TRUST_LABEL.search(added):
            problems.append(f"data_trust_label other than SYNTHETIC_OR_PAPER added in {p}")
    if any(p == CONFIG for _, p, _ in changes) or base == EMPTY_TREE:
        raw = _blob(target, CONFIG)
        problems += check_gate_source(raw.decode("utf-8", "replace") if raw is not None else None, label)
    if lint:
        for st, p, _ in changes:
            if st == "D" or not p.endswith(".py"):
                continue
            new = _pyflakes((_blob(target, p) or b"").decode("utf-8", "replace"), p)
            if new is None:
                notes.append("pyflakes not installed for this interpreter — lint skipped (set PYTHON to a venv with pyflakes)")
                break
            old = _pyflakes((_blob(base, p) or b"").decode("utf-8", "replace"), p) if base != EMPTY_TREE else Counter()
            introduced = new - (old or Counter())
            if introduced:
                problems.append(f"pyflakes (new findings) {p}: " + "; ".join(sorted(introduced.elements())))
    return problems, notes


def cmd_pre_commit() -> int:
    base = "HEAD" if _has_head() else EMPTY_TREE
    problems, notes = check_change(base, "index", "index", lint=True)
    return _report("pre-commit", problems, {"notes": notes})


def cmd_pre_push(stdin: str) -> int:
    problems, checked = [], 0
    for line in stdin.splitlines():
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 4:
            problems.append("malformed pre-push line refused")
            continue
        local_ref, local_sha, remote_ref, remote_sha = parts
        if remote_ref in PROTECTED_REFS:
            problems.append(f"push to protected ref {remote_ref} refused (owner-merge only; PR #2 head preserved)")
        if ZERO.match(local_sha):
            problems.append(f"branch deletion refused: {remote_ref}")
            continue
        if not ZERO.match(remote_sha):
            if subprocess.run(["git", "cat-file", "-e", f"{remote_sha}^{{commit}}"], cwd=ROOT, capture_output=True).returncode != 0:
                problems.append(f"remote tip {remote_sha[:12]} of {remote_ref} is not available locally — fetch first; push refused until fast-forward can be proven")
                continue
            if subprocess.run(["git", "merge-base", "--is-ancestor", remote_sha, local_sha], cwd=ROOT, capture_output=True).returncode != 0:
                problems.append(f"non-fast-forward push refused for {remote_ref} (no history rewrite)")
                continue
            revs = _git("rev-list", "--reverse", f"{remote_sha}..{local_sha}").split()
        else:
            revs = _git("rev-list", "--reverse", local_sha, "--not", "--remotes").split()
        for c in revs:  # NEW-06: every pushed commit, not only the tip
            parents = _git("rev-list", "--parents", "-n", "1", c).split()[1:]
            for parent in parents or [EMPTY_TREE]:
                pr, _ = check_change(parent, c, c[:12], lint=False)
                problems += [f"{c[:12]}: {x}" for x in pr]
            checked += 1
        problems += [f"tip {local_sha[:12]}: {x}" for x in check_gate_source((_blob(local_sha, CONFIG) or b"").decode("utf-8", "replace") or None, local_sha[:12])]
    return _report("pre-push", sorted(set(problems), key=problems.index), {"commits_checked": checked})


def validate_state(state, head: str | None = None) -> list[str]:
    if not isinstance(state, dict):
        return ["EXECUTION_STATE must be a JSON object"]
    problems = []
    for key in ("repository", "branch", "base_sha", "head_sha", "resume_point", "tasks", "policy_version", "gates"):
        if key not in state:
            problems.append(f"EXECUTION_STATE missing key: {key}")
    tasks = state.get("tasks", [])
    if not isinstance(tasks, list) or not tasks:
        return problems + ["EXECUTION_STATE.tasks must be a non-empty list"]
    gates = state.get("gates")
    if not isinstance(gates, dict) or any(str(gates.get(k)) != v for k, v in CLOSED_GATES.items()):
        problems.append(f"EXECUTION_STATE.gates must record the closed defaults {CLOSED_GATES}")
    ids = set()
    for t in tasks:
        if not isinstance(t, dict):
            problems.append("task entry is not an object")
            continue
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
        if st in EVIDENCED and not str(t.get("evidence") or "").strip():
            problems.append(f"{tid}: {st} without evidence")
        if not t.get("owner_agent"):
            problems.append(f"{tid}: no owner_agent")
    open_unblocked = [t.get("id") for t in tasks if isinstance(t, dict) and t.get("status") in {"NOT_STARTED", "IN_PROGRESS"}]
    if state.get("declared_complete") and open_unblocked:
        problems.append(f"declared_complete while unblocked tasks remain: {open_unblocked}")
    hs = state.get("head_sha")
    if head and isinstance(hs, str):
        if subprocess.run(["git", "cat-file", "-e", f"{hs}^{{commit}}"], cwd=ROOT, capture_output=True).returncode != 0:
            problems.append(f"head_sha {hs[:12]} is not a commit in this repository")
        elif subprocess.run(["git", "merge-base", "--is-ancestor", hs, head], cwd=ROOT, capture_output=True).returncode != 0:
            problems.append(f"head_sha {hs[:12]} is not HEAD or an ancestor of HEAD")
        else:
            after = [p for _, p, _ in _changes(hs, head)]
            stray = [p for p in after if not p.startswith(RECORDS_ONLY)]
            if stray:
                problems.append(f"head_sha {hs[:12]} is stale: later commits change non-record files ({len(stray)}, e.g. {stray[0]})")
    return problems


def cmd_handoff() -> int:
    f = ROOT / "docs" / "execution" / "EXECUTION_STATE.json"
    if not f.exists():
        return _report("handoff", ["docs/execution/EXECUTION_STATE.json missing — write a handoff before stopping"], {})
    try:
        state = json.loads(f.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return _report("handoff", [f"EXECUTION_STATE.json invalid JSON: {e}"], {})
    head = _git("rev-parse", "HEAD").strip() if _has_head() else None
    problems = validate_state(state, head)
    if not (ROOT / "docs" / "execution" / "HANDOFF.md").exists():
        problems.append("docs/execution/HANDOFF.md missing")
    n = len(state.get("tasks", [])) if isinstance(state, dict) and isinstance(state.get("tasks"), list) else 0
    return _report("handoff", problems, {"tasks": n})


def _report(name: str, problems: list[str], extra: dict) -> int:
    status = "REFUSED" if problems else "PASS"
    print(redact(json.dumps({"guard": name, "policy_version": POLICY_VERSION, "status": status, **extra, "problems": problems}, ensure_ascii=False, indent=1)))
    return 1 if problems else 0


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    try:
        if cmd == "pre-commit":
            return cmd_pre_commit()
        if cmd == "pre-push":
            return cmd_pre_push(sys.stdin.read())
        if cmd == "handoff":
            return cmd_handoff()
        if cmd == "gates":
            f = ROOT / CONFIG
            return _report("gates", check_gate_source(f.read_text(encoding="utf-8") if f.exists() else None, "worktree"), {})
    except RuntimeError as e:  # fail closed, never a traceback
        return _report(cmd, [redact(str(e))], {})
    print(f"unknown sub-command {cmd!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
