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

v1.2.0 closed independent-QA round 1 (NEW-01..12, docs/execution/QA_GUARD_INDEPENDENT_2026-12-14.md);
v1.3.0 closes round 2 (R2-01..15, docs/execution/QA_GUARD_INDEPENDENT_ROUND2_2026-12-14.md): gates are
now judged BEHAVIOURALLY (v1.4.0, round 3: is_verified_live probed, DATA_SOURCE unset and mock,
whole backend/ + root files exported, pydantic boolean spellings, CI handoff on the PR head) — the changed tree's backend is imported in a clean subprocess (no ambient env,
no .env) and the resolved Settings / trust context must be closed — in addition to the AST pin.

Scope of "never prints a secret value": the documented key formats in SECRET_RULES (redact()) plus
non-placeholder env-template values (never echoed). pyflakes source-line echoes are dropped. Split or
encoded (base64) secrets are out of scope. Enforcement is client-side by design; CI re-runs `range`
and `handoff` so a --no-verify push is still caught on the server-side check run.
"""
from __future__ import annotations

import ast
import os
import shutil
import tempfile
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_VERSION = "EXEC-GUARD-1.5.7 (2026-12-17, round-11 NEW-R11-03 CLI quote/empty-value regression; independent-QA round-10: restore 1.5.4 line/CLI rules beside the AST check NEW-R10-02, uvicorn env-file variable NEW-R10-03, config.py shapes NEW-R10-01, dotenv alias/stream + JS concat NEW-R10-04, compose flow/-f NEW-R10-05, symlinks NEW-R10-06)"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
ZERO = re.compile(r"^0+$")

PROTECTED_REFS = {"refs/heads/main", "refs/heads/master", "refs/heads/release/web-rc1"}
# case-insensitive (NEW-09); -journal / -wal / -shm for every sqlite family
PROTECTED_PATH_PATTERNS = [
    re.compile(r"(^|/)\.env($|\.(?!(example|sample|template)$))", re.I),
    re.compile(r"(^|/)(\.envrc|[^/]+\.env)$", re.I),
    re.compile(r"\.(pem|key|p12|pfx|jks|keystore)$", re.I),
    re.compile(r"(^|/)data/.*\.(db|sqlite|sqlite3)([-.][^/]*)?$", re.I),
    re.compile(r"(^|/)data/.*\.(sql|dump|bak)(\.[^/]*)?$", re.I),
    re.compile(r"(^|/)data/backups/", re.I),
    re.compile(r"(^|/)data/market_cache\.json$", re.I),
]
# Owner-sourced material: no add/modify/delete/rename/type-change without a recorded migration (NEW-05).
IMMUTABLE_PREFIXES = ("docs/governance/amendment_sources_2026-10-02/",)
_T = r"(?![0-9A-Za-z_-])"  # token end: no \b, so a key ending in '-' or '_' still matches (NEW-07)
_S = r"(?:(?<![0-9A-Za-z_-])|(?<=\\[nrtu]))"  # R2-10: a JSON/escaped "\\n" before a token still matches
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
# R2-07: a placeholder is an exact token or a letters-only phrase — never a prefix followed by digits
PLACEHOLDER = re.compile(r"^(|[\"']{2}|<[^>]*>|\$\{[^}]*\}|none|null|false|true|0|changeme|x+|"
                         r"(your|change|replace|example|dummy|placeholder|todo|insert|put|set)([_-][a-z]+)*)$", re.I)
URL_CRED = re.compile(r"://[^/\s:@]+:([^@\s]+)@")
# R2-04: dict, keyword and annotated forms; an f-string interpolation is not a label value
TRUST_LABEL = re.compile(r"""data_trust_label["']?\]?\s*(:\s*[A-Za-z_][\w.\[\]| ]*)?\s*[:=]\s*[rbuRBU]?["'](?!SYNTHETIC_OR_PAPER["'])(?!\{)""")
# R2-03: gate values outside Python (env templates, compose, CI, shell, installer) and env writes in app code
# NEW-R3-03: pydantic's spellings (t/y/1/true/yes/on, f/n/0/false/no/off); separators "=", ":", ",", or
# whitespace (Dockerfile `ENV X 1`, PowerShell SetEnvironmentVariable('X','1'))
_TRUE, _FALSE = r"(1|t|true|y|yes|on)", r"(0|f|false|n|no|off)"
# NEW-R4-02: subscript forms os.environ["X"] = / process.env["X"] = (quote + "]" before the separator)
_SEP = r"""[\"']?\]?\s*(?:[:=,]|\s)\s*[\"']?\s*"""
# env-variable names are matched case-sensitively (NEW-R4-01: `{"ai2_enabled": True}` examples are not env writes)
GATE_ENV_OPEN = re.compile(r"\b(AI2_ENABLED|SCHEDULER_ENABLED)\b" + _SEP + r"(?i:" + _TRUE + r")\b")
LIMITER_OFF = re.compile(r"\bRATE_LIMIT_ENABLED\b" + _SEP + r"(?i:" + _FALSE + r")\b")
# NEW-R5-01: pydantic-settings reads env names case-INsensitively, so outside backend/app Python
# (env files, compose, Dockerfile, launchers, Electron, systemd, Makefile) names match in any case
GATE_ENV_OPEN_ANYCASE = re.compile(r"\b(AI2_ENABLED|SCHEDULER_ENABLED)\b" + _SEP + _TRUE + r"\b", re.I)
LIMITER_OFF_ANYCASE = re.compile(r"\bRATE_LIMIT_ENABLED\b" + _SEP + _FALSE + r"\b", re.I)
# NEW-R6-01: installer / registry / script hosts (NSIS .nsh/.nsi, Inno .iss, .reg, VBScript, .psd1, plists) are scanned too
CONFIG_FILE = re.compile(r"(^|/)(Makefile|[^/]+\.(service|mk)|[^/]*\.env(\.[^/]*)?|\.env[^/]*|[^/]+\.(ya?ml|toml|ini|cfg|conf|sh|ps1|psm1|psd1|bat|cmd|json|js|mjs|cjs|ts|py|nsh|nsi|iss|reg|vbs|wsf|plist|properties|desktop|xml)|Dockerfile[^/]*|Containerfile[^/]*|Procfile)$", re.I)
_GATES = r"(AI2_ENABLED|SCHEDULER_ENABLED)"
_ANY_GATE = r"(AI2_ENABLED|SCHEDULER_ENABLED|RATE_LIMIT_ENABLED)"
_PS_WRITERS = r"\b(New-Item|ni|Set-Content|sc|Add-Content|ac|Set-Item|si|New-ItemProperty|Set-ItemProperty|Copy-Item|cpi|Rename-Item)"
_CLOSED_V = r"""["']?\s*(0|f|false|n|no|off)\s*["']?"""
_OPEN_V = r"""["']?\s*(1|t|true|y|yes|on)\s*["']?"""
# NEW-R6-01: default / fallback / indirection forms that RESOLVE open (shell, compose, Node, PowerShell, Dockerfile)
GATE_INDIRECT_OPEN = [
    re.compile(r"\$\{\s*" + _GATES + r"\s*:?[-=](?!" + _CLOSED_V + r"\})", re.I),
    re.compile(r"\$\{\s*RATE_LIMIT_ENABLED\s*:?[-=](?!" + _OPEN_V + r"\})", re.I),
    re.compile(r"process\.env(\.|\[\s*[\"'`])" + _GATES + r"[\"'`]?\]?\s*(\|\||\?\?)(?!\s*" + _CLOSED_V + r"(?![\w.$]))", re.I),
    re.compile(r"process\.env(\.|\[\s*[\"'`])RATE_LIMIT_ENABLED[\"'`]?\]?\s*(\|\||\?\?)(?!\s*" + _OPEN_V + r"(?![\w.$]))", re.I),
    # NAME = $VAR / NAME=${OTHER} / $env:NAME = $one — anything but a self-reference ${NAME...} or $env:NAME
    re.compile(r"\b" + _GATES + r"""\b["'`]?\]?\s*(?:=|:|\s)\s*["']?\$(?!\{?\s*(?:env:)?(?:AI2_ENABLED|SCHEDULER_ENABLED|RATE_LIMIT_ENABLED)\b)""", re.I),
    re.compile(r"\bRATE_LIMIT_ENABLED\b[\"'`]?\]?\s*(?:=|:|\s)\s*[\"']?\$(?!\{?\s*(?:env:)?RATE_LIMIT_ENABLED\b)", re.I),
    # os.environ[...] / process.env.X assignment from anything that is not a literal closed value
    # NEW-R7-04: Makefile ?= := ::= +=, ${GATE:+...}, backticks, %VAR%, PowerShell SetEnvironmentVariable / Set-Item
    re.compile(r"\b" + _GATES + r"\s*(\?=|::=|:=|\+=)(?!\s*" + _CLOSED_V + r"\s*(#.*)?$)", re.I | re.M),
    # NEW-R8-03: Makefile shell assignment `!=` (value is a command), PowerShell ${env:GATE} = / New-Item Env:,
    # batch `setx GATE <non-literal>`
    re.compile(r"\b(AI2_ENABLED|SCHEDULER_ENABLED|RATE_LIMIT_ENABLED)\s*!=", re.I),
    re.compile(r"\$\{\s*env:" + _GATES + r"\s*\}\s*=(?!=)(?!\s*" + _CLOSED_V + r"\s*(;|$|#))", re.I | re.M),
    re.compile(r"\$\{\s*env:RATE_LIMIT_ENABLED\s*\}\s*=(?!=)(?!\s*" + _OPEN_V + r"\s*(;|$|#))", re.I | re.M),
    re.compile(_PS_WRITERS + r"\b[^\n]*\bEnv:\\?" + _ANY_GATE + r"\b", re.I),
    # NEW-R9-06: Env: provider path held in a string/variable, registry writes to the user/system environment
    re.compile(r"[\"']Env:\\?" + _ANY_GATE + r"\b", re.I),
    re.compile(r"\breg(\.exe)?\s+add\b[^\n]*Environment[^\n]*\b" + _ANY_GATE + r"\b", re.I),
    re.compile(r"\bsetx(\.exe)?\s+([/-]m\s+)?[\"']?" + _GATES + r"[\"']?\s+(?!" + _CLOSED_V + r"(\s|$))", re.I),
    re.compile(r"\bsetx(\.exe)?\s+([/-]m\s+)?[\"']?RATE_LIMIT_ENABLED[\"']?\s+(?!" + _OPEN_V + r"(\s|$))", re.I),
    re.compile(r"\bRATE_LIMIT_ENABLED\s*(\?=|::=|:=|\+=)(?!\s*" + _OPEN_V + r"\s*(#.*)?$)", re.I | re.M),
    re.compile(r"\$\{\s*(AI2_ENABLED|SCHEDULER_ENABLED|RATE_LIMIT_ENABLED)\s*:?\+", re.I),
    re.compile(r"\b(AI2_ENABLED|SCHEDULER_ENABLED|RATE_LIMIT_ENABLED)\b[\"']?\s*(?:=|:)\s*[\"']?\s*(`|%[^%\s]+%|!\w+!)", re.I),
    re.compile(r"SetEnvironmentVariable\s*\(\s*[\"']" + _GATES + r"[\"']\s*,(?!\s*" + _CLOSED_V + r"\s*[,)])", re.I),
    re.compile(r"SetEnvironmentVariable\s*\(\s*[\"']RATE_LIMIT_ENABLED[\"']\s*,(?!\s*" + _OPEN_V + r"\s*[,)])", re.I),
    re.compile(r"Set-Item\b[^\n]*\benv:" + _GATES + r"\b[^\n]*-Value\s+(?!" + _CLOSED_V + r"(\s|$))", re.I),
    re.compile(r"(os\.environ\s*\[\s*[\"']|process\.env(\.|\[\s*[\"'`]))" + _GATES + r"""[\"'`]?\]?\s*=(?!=)(?!\s*""" + _CLOSED_V + r"\s*(;|$|\)|,))", re.I | re.M),
]
# NEW-R6-02 / NEW-R5-03: an env-file style line opening a gate is refused in ANY file outside docs/tests,
# whatever its name or directory (compose `env_file:` / pydantic `env_file=` can load any path)
ENV_LINE_OPEN = re.compile(r"^\s*(export\s+|set\s+)?" + _GATES + r"\s*=\s*" + _OPEN_V + r"\s*(#.*)?$", re.I | re.M)
ENV_LINE_LIMITER_OFF = re.compile(r"^\s*(export\s+|set\s+)?RATE_LIMIT_ENABLED\s*=\s*" + _CLOSED_V + r"\s*(#.*)?$", re.I | re.M)
# NEW-R8-02 (1.5.4): env-file REFERENCES are allow-listed. pydantic `env_file=` / `_env_file=`, compose
# `env_file:` (scalar, flow list, block list, long `path:` form), `--env-file`, python-dotenv load_dotenv()/
# dotenv_values() may only name these paths; anything else (a fixture under e2e/ or backend/tests/, a variable)
# is refused, because the env-line rule cannot see every file that might be loaded.
ENV_FILE_ALLOWED = {".env", "./.env", ".env.example", "./.env.example"}
_FLAG = "--env" + "-file"  # spelled in two pieces so this module does not trip its own CLI rule
# NEW-R10-03 (1.5.6): uvicorn reads its env file from this variable; no runtime file outside the test suites
# and docs may name it at all
_UV_ENVFILE_VAR = re.compile(r"UVICORN_ENV" r"_FILE", re.I)
_PY_ENV_FILE = re.compile(r"\b_?env_file\s*=\s*(?P<v>[^\n]*)")
_DOTENV_CALL = re.compile(r"\b(load_dotenv|dotenv_values)\s*\((?P<v>[^\n]*)")
# NEW-R11-03 (1.5.7): any run of leading quotes (''path, "'path) is consumed, and an EMPTY value (the path comes
# from a variable / concatenation, e.g. '--env-file ' + path) is refused rather than skipped
_CLI_ENV_FILE = re.compile(r"--env-file(?:\s*=\s*|\s+)(?P<v>[\"'`]*[^\s;&|\"'`)\],]*)")
_YAML_ENV_FILE = re.compile(r"^(?P<ind>\s*)-?\s*[\"']?env_file[\"']?\s*:\s*(?P<v>[^#\n]*)", re.M)
_YAML_ENV_FILE_INLINE = re.compile(r"[{,]\s*[\"']?env_file[\"']?\s*:\s*(?P<v>\[[^\]]*\]|[^,}\n]*)")
_COMPOSE_NAME = re.compile(r"(^|/)(docker-)?compose[^/]*\.ya?ml$|(^|/)docker-compose[^/]*\.ya?ml$", re.I)
_COMPOSE_PULL = re.compile(r"^\s*-?\s*[\"']?(include|extends|env_file_from)[\"']?\s*:", re.M)
_QUOTED = re.compile(r"""[rbuRBUfF]?(["'])(.*?)\1""")


def _env_file_problems(path: str, blob: str) -> list[str]:
    bad: list[str] = []
    is_yaml = bool(re.search(r"\.ya?ml$", path, re.I))
    if path.endswith(".py"):
        bad += _py_env_source_problems(blob, strict=(path == CONFIG))
    # NEW-R10-02 (1.5.6): the 1.5.4 line rule runs BESIDE the AST check (an env_file= inside exec()/a string
    # is invisible to the AST); settings/dotenv loaders matter where they execute: the backend and top level
    if path.endswith(".py") and (path.startswith("backend/") or "/" not in path):
        bad += _py_line_env_problems(blob)
    # The guard's own source names the flag in its diagnostics (its history would otherwise refuse itself under
    # a later rule); it is a CODEOWNERS file and never launches the backend with an env file. Documented residual.
    for m in ([] if path == "scripts/exec_guard.py" else _CLI_ENV_FILE.finditer(blob)):
        x = m.group("v").strip("\"'`")
        if x not in ENV_FILE_ALLOWED:
            bad.append(f"env-file CLI flag value {x[:60]!r} not on the allow-list" if x else
                       "env-file CLI flag without a literal path (variable / concatenation)")
    if is_yaml:
        # NEW-R9-03: flow-mapping services and quoted keys; compose include:/extends: pull in YAML from anywhere
        for m in _YAML_ENV_FILE_INLINE.finditer(blob):
            vals = [x.strip().strip("\"'") for x in m.group("v").strip("[] ").split(",") if x.strip()]
            bad += [f"env_file {x[:60]!r} not on the allow-list" for x in vals if x not in ENV_FILE_ALLOWED] or \
                ([] if vals else ["env_file with no resolvable path"])
        if _COMPOSE_NAME.search(path) and (_COMPOSE_PULL.search(blob) or
                                           re.search(r"[{,]\s*[\"']?(include|extends)[\"']?\s*:", blob)):
            bad.append("compose include:/extends: pulls in another YAML file (not judged by the env-file allow-list)")
        lines = blob.splitlines()
        for i, line in enumerate(lines):
            m = _YAML_ENV_FILE.match(line)
            if not m:
                continue
            v = m.group("v").strip()
            vals: list[str] = []
            if v:
                v = v.strip("[]")
                vals = [x.strip().strip("\"'") for x in v.split(",") if x.strip()]
            else:  # block list (incl. long syntax `- path: x`)
                ind = len(m.group("ind"))
                for nxt in lines[i + 1:]:
                    if not nxt.strip() or nxt.strip().startswith("#"):
                        continue
                    if len(nxt) - len(nxt.lstrip()) <= ind and not nxt.lstrip().startswith("-"):
                        break
                    mm = re.match(r"^\s*-\s*(path\s*:\s*)?(?P<p>[^#\n]+)", nxt) or re.match(r"^\s*path\s*:\s*(?P<p>[^#\n]+)", nxt)
                    if mm:
                        vals.append(mm.group("p").strip().strip("\"'"))
                    elif len(nxt) - len(nxt.lstrip()) <= ind:
                        break
            if not vals:
                bad.append("env_file with no resolvable path")
            bad += [f"env_file {x[:60]!r} not on the allow-list" for x in vals
                    if x not in ENV_FILE_ALLOWED and not re.match(r"^(required|format)\s*:", x)]
    return bad


def _py_line_env_problems(blob: str) -> list[str]:
    """The EXEC-GUARD-1.5.4 line rule, kept beside the 1.5.5 AST check (NEW-R10-02)."""
    bad: list[str] = []
    for m in _PY_ENV_FILE.finditer(blob):
        v = m.group("v").strip()
        if v.startswith("="):  # comparison, not an assignment
            continue
        if v[:1] in "([":
            close, depth, end = {"(": ")", "[": "]"}[v[0]], 0, len(v)
            for j, ch in enumerate(v):
                depth += ch == v[0]
                depth -= ch == close
                if depth == 0:
                    end = j
                    break
            arg = v[:end + 1]
        else:
            mq = re.match(r"""^[rbuRBU]?(["']).*?\1""", v)
            arg = mq.group(0) if mq else ""
        vals = [q[1] for q in _QUOTED.findall(arg)]
        if not arg or (v[:1] in "([" and re.search(r"[A-Za-z_]\w*\s*[,)\]]", re.sub(r"""(["']).*?\1""", "", arg))):
            bad.append(f"env_file set from a non-literal value ({v[:40]!r})")
        bad += [f"env_file {x!r} not on the allow-list" for x in vals if x not in ENV_FILE_ALLOWED]
    for m in _DOTENV_CALL.finditer(blob):
        v = m.group("v").strip()
        if v.startswith(")"):
            continue
        vals = [q[1] for q in _QUOTED.findall(v.split(")")[0])]
        if not vals:
            bad.append(f"{m.group(1)}() with a non-literal path ({v[:40]!r})")
        bad += [f"{m.group(1)}({x!r}) not on the allow-list" for x in vals if x not in ENV_FILE_ALLOWED]
    return bad


# NEW-R9-01/02/04 (1.5.5): Python env sources are judged on the AST, not on lines. Any keyword argument, dict
# key, assignment target or annotated class attribute named like an env-file / secrets source must be a literal
# on the allow-list (secrets dirs: only None); load_dotenv()/dotenv_values() take no path or an allow-listed
# literal; an argv list element "--env-file" must be followed by an allow-listed literal. Anything computed
# (concatenation, and/or, if-else, a name, a call, an f-string, **unpacking into a settings call) is refused.
_ENV_FILE_NAMES = {"env_file", "_env_file", "env_files", "dotenv_path", "envfile"}
_SECRETS_NAMES = {"secrets_dir", "_secrets_dir"}
_DOTENV_FUNCS = {"load_dotenv", "dotenv_values", "find_dotenv"}
_SETTINGS_CALLS = {"SettingsConfigDict", "ConfigDict", "Settings", "BaseSettings"}
# NEW-R10-01 (1.5.6): in the gate config module, model_config may only be built by a literal call/dict; any
# mutation method, dict() built from pairs, computed key or dynamic code execution is refused outright
_MUTATORS = {"update", "__setitem__", "setdefault", "__ior__", "__or__", "fromkeys"}
_DYNAMIC = {"exec", "eval", "compile", "__import__", "import_module", "setattr", "globals", "locals", "vars"}


def _lit_ok(node: ast.AST | None, secrets: bool) -> bool:
    if node is None:
        return True
    if isinstance(node, ast.Constant) and node.value is None:
        return True
    if secrets:
        return False
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value in ENV_FILE_ALLOWED
    if isinstance(node, (ast.Tuple, ast.List)):
        return bool(node.elts) and all(isinstance(e, ast.Constant) and isinstance(e.value, str)
                                       and e.value in ENV_FILE_ALLOWED for e in node.elts)
    return False


def _name_of(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        k = node.slice
        if isinstance(k, ast.Constant) and isinstance(k.value, str):
            return k.value
        return "<computed-key>"
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return ""


def _py_env_source_problems(src: str, strict: bool = False) -> list[str]:
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return ["Python file does not parse (env sources cannot be judged)"]
    bad: list[str] = []

    def judge(name: str, value: ast.AST | None, where: str) -> None:
        low = name.lower()
        if low in _ENV_FILE_NAMES and not _lit_ok(value, False):
            bad.append(f"{where} {name} is not an allow-listed literal (line {getattr(value, 'lineno', '?')})")
        elif low in _SECRETS_NAMES and not _lit_ok(value, True):
            bad.append(f"{where} {name} must be None (pydantic secrets dir is a second file source; line {getattr(value, 'lineno', '?')})")

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            # NEW-R10-04: a dotenv loader imported under another name escapes the call-name rule
            mod = getattr(node, "module", None) or ""
            for a in node.names:
                if (mod.split(".")[0] == "dotenv" or a.name.split(".")[0] == "dotenv") and a.asname and a.asname != a.name:
                    bad.append(f"dotenv imported under an alias {a.asname!r} (line {node.lineno})")
                if mod.split(".")[0] == "dotenv" and a.name == "*":
                    bad.append(f"star import from dotenv (line {node.lineno})")
        if strict and isinstance(node, ast.Dict):
            for k in node.keys:
                if k is not None and not (isinstance(k, ast.Constant) and isinstance(k.value, str)):
                    bad.append(f"computed dict key in {CONFIG} (line {node.lineno})")
        if isinstance(node, ast.Call):
            fname = _name_of(node.func)
            if fname in _DOTENV_FUNCS and any(kw.arg in ("stream", "dotenv_path") or kw.arg is None for kw in node.keywords):
                kws = [kw for kw in node.keywords if kw.arg in ("stream", "dotenv_path") or kw.arg is None]
                if any(kw.arg != "dotenv_path" or not _lit_ok(kw.value, False) for kw in kws):
                    bad.append(f"{fname}() with stream=/**kwargs/non-literal dotenv_path (line {node.lineno})")
            if strict:
                if fname in _DYNAMIC:
                    bad.append(f"dynamic code/attribute call {fname}() in {CONFIG} (line {node.lineno})")
                if fname in _MUTATORS and isinstance(node.func, ast.Attribute):
                    bad.append(f"mutation method .{fname}() in {CONFIG} (line {node.lineno})")
                if fname == "dict" and node.args:
                    bad.append(f"dict() built from positional pairs in {CONFIG} (line {node.lineno})")
            is_uvicorn_run = isinstance(node.func, ast.Attribute) and node.func.attr == "run" and \
                isinstance(node.func.value, ast.Name) and node.func.value.id == "uvicorn"
            for kw in node.keywords:
                if kw.arg is None:  # **unpacking
                    if isinstance(kw.value, ast.Dict):
                        continue  # judged as a dict literal below
                    if fname in _SETTINGS_CALLS or is_uvicorn_run:
                        bad.append(f"**unpacking into {fname}() hides settings keys (line {node.lineno})")
                else:
                    judge(kw.arg, kw.value, "keyword")
            if fname in _DOTENV_FUNCS:
                if node.args and not _lit_ok(node.args[0], False):
                    bad.append(f"{fname}() with a path that is not an allow-listed literal (line {node.lineno})")
        elif isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values):
                if k is None:
                    continue
                judge(_name_of(k), v, "dict key")
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                for tt in (t.elts if isinstance(t, (ast.Tuple, ast.List)) else [t]):
                    n = _name_of(tt)
                    if n == "<computed-key>" and isinstance(tt, ast.Subscript) and "model_config" in ast.unparse(tt.value):
                        bad.append(f"model_config written with a computed key (line {node.lineno})")
                    judge(n, node.value, "assignment")
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
            n = _name_of(node.target)
            if isinstance(node, ast.AugAssign) and n.lower() in _ENV_FILE_NAMES | _SECRETS_NAMES:
                bad.append(f"augmented assignment to {n} (line {node.lineno})")
            elif isinstance(node, ast.AnnAssign):
                judge(n, node.value, "annotated attribute")
        elif isinstance(node, (ast.List, ast.Tuple)):
            elts = node.elts
            for i, e in enumerate(elts):
                if isinstance(e, ast.Constant) and isinstance(e.value, str):
                    if e.value == _FLAG:
                        nxt = elts[i + 1] if i + 1 < len(elts) else None
                        if not (isinstance(nxt, ast.Constant) and nxt.value in ENV_FILE_ALLOWED):
                            bad.append(f"argv env-file flag without an allow-listed literal path (line {e.lineno})")
                    elif e.value.startswith(_FLAG + "=") and e.value.split("=", 1)[1] not in ENV_FILE_ALLOWED:
                        bad.append(f"argv env-file flag with a path off the allow-list (line {e.lineno})")
    return bad


# NEW-R9-04: argv arrays in JS/TS launchers (Electron spawns the shipped backend)
_JS_ARGV_ENV_FILE = re.compile(r"""["'`]--env""" r"""-file(?:=(?P<eq>[^"'`]*))?["'`]\s*(?:,\s*["'`](?P<nx>[^"'`]*)["'`])?""")


def _js_env_file_problems(blob: str) -> list[str]:
    bad = []
    # NEW-R10-04 (1.5.6): join adjacent string literals ('--env' + '-file') and inline ${'literal'} pieces
    norm = blob
    for _ in range(4):
        norm = re.sub(r"""(["'`])\s*\+\s*(["'`])""", "", norm)
        norm = re.sub(r"""\$\{\s*(["'])([^"'`]*)\1\s*\}""", r"\2", norm)
    if re.search(r"""--env["'`]?\s*\+|\$\{[^}]*\}\s*-file|--env\$\{""", norm):
        bad.append("argv env-file flag assembled from non-literal pieces")
    for m in _JS_ARGV_ENV_FILE.finditer(norm):
        val = m.group("eq") if m.group("eq") is not None else m.group("nx")
        if val is None or val not in ENV_FILE_ALLOWED:
            bad.append(f"argv env-file flag with {('path ' + repr(val[:60])) if val else 'no literal path'} off the allow-list")
    return bad


# NEW-R5-02: settings mutation by attribute / __dict__ / setattr in application code (conditional or not)
PY_SETTINGS_MUTATION = re.compile(r"(object\.__setattr__|\bsetattr\s*\(|__dict__|\bvars\s*\()[^\n]*\b(ai2_enabled|scheduler_enabled|rate_limit_enabled)\b", re.I)
# NEW-R4-05: only the test suites and docs are exempt, not any directory that happens to be called test/
NON_RUNTIME = re.compile(r"^(docs/|backend/tests/|e2e/)")
# NEW-R6-02: only browser-executed frontend assets are exempt from the env-name rules (they cannot set server env);
# any other file under frontend/ (env files, yaml, json, scripts) is judged like the rest of the tree
# NEW-R7-05: env_file= / env_file: can point at ANY path (a .css under frontend/, a docs page), so the env-file
# line rule exempts only the test suites, whose fixtures never ship
ENV_LINE_EXEMPT = re.compile(r"^(backend/tests/|e2e/)")
FRONTEND_BROWSER = re.compile(r"^frontend/.*\.(js|mjs|css|html|htm|svg|webmanifest|map)$", re.I)
# NEW-R4-01 (round 4): the 1.4.0 CONST_COND / GATE_LITERAL shape rules were removed — they refused
# legitimate code (9 existing `while True:` loops, comments, unrelated `verified` locals) while
# trivially sidestepped; use-site regressions are caught by the product suite (e.g.
# test_ai2_service::test_ai2_disabled_by_default_gates_before_transport) and gate VALUES by the probe.
PY_ENV_WRITE = re.compile(r"(os\.environ\s*(\[|\.setdefault|\.update)|os\.putenv|setenv)\s*\(?[^\n]*\b(AI2_ENABLED|SCHEDULER_ENABLED|RATE_LIMIT_ENABLED)\b", re.I)  # NEW-R5-02: any case

CONFIG = "backend/app/core/config.py"
GATE_SETTINGS = {"ai2_enabled": ("AI2_ENABLED", "0"), "scheduler_enabled": ("SCHEDULER_ENABLED", "0")}
TERMINAL = {"RUNTIME_VERIFIED", "OPERATIONALLY_VERIFIED", "REJECTED"}
EVIDENCED = {"TESTED", "INTEGRATION_VERIFIED", "RUNTIME_VERIFIED", "OPERATIONALLY_VERIFIED"}
ALLOWED = TERMINAL | EVIDENCED | {"NOT_STARTED", "IN_PROGRESS", "IMPLEMENTED", "OWNER_GATED", "BLOCKED"}
CLOSED_GATES = {"AI2_ENABLED": "0", "SCHEDULER_ENABLED": "0", "verified": "False", "trust": "SYNTHETIC_OR_PAPER"}
RECORDS_ONLY = ("docs/execution/",)
RECORD_SUFFIXES = (".md", ".json")  # H3: no executable code may hide under the records path
HEX40 = re.compile(r"^[0-9a-f]{40}$")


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


def _is_symlink(rev: str, path: str) -> bool:
    out = _git("ls-files", "-s", "--", path) if rev == "index" else _git("ls-tree", rev, "--", path)
    return out.startswith("120000")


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
            if path.lower().startswith(tuple(x.lower() for x in IMMUTABLE_PREFIXES)):  # NEW-R6-06
                problems.append(f"immutable owner source changed (status {st}) without a recorded migration decision: {path}")
        if st == "D":
            continue
        for rx in PROTECTED_PATH_PATTERNS:
            if rx.search(p):
                problems.append(f"protected path in change: {p} (rule {rx.pattern})")
    return problems


def scan_text_for_secrets(name: str, text: str) -> list[str]:
    variants = [text, name]
    if "\0" in text:  # R2-06: UTF-16 LE/BE (PowerShell 5 default) — scan the NUL-stripped view too
        variants.append(text.replace("\0", ""))
    hits = []
    for rule, rx in SECRET_RULES:
        if any(rx.search(v) for v in variants):
            hits.append(f"credential material ({rule}) in {redact(name)} — value withheld")
    if ENV_TEMPLATE.search(name):
        for line in text.splitlines():
            m = ENV_SECRET_KEY.match(line)
            if m:
                val = m.group(4).split(" #")[0].strip()
                if not PLACEHOLDER.match(val.strip("\"'")):
                    hits.append(f"non-placeholder value for {m.group(2)} in env template {name} — value withheld")
            c = URL_CRED.search(line)
            if c and not PLACEHOLDER.match(c.group(1)):
                hits.append(f"credential inside a URL in env template {name} — value withheld")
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
    except (MemoryError, RecursionError, ValueError) as e:  # R2-09: pathological source fails closed with a reason
        return [f"gate file cannot be parsed ({where}): {type(e).__name__}"]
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
        # keep only "file:line:col: message" lines; source-line echoes (syntax errors) are dropped (R2-11)
        if not re.match(r"^[^:\n]+:\d+:", m):
            continue
        msgs.append(re.sub(r"^[^:]*:\d+:(\d+:)?\s*", "", m.strip()))
    return Counter(msgs)  # multiset (NEW-10): a second copy of an existing finding is new


PROBE = r"""
import json, os, sys, time
marker = sys.stdin.readline().strip()
backend = sys.argv[1]
sys.path.insert(0, backend)
out = {}
try:
    from app.core import config
    s = config.get_settings()
    out["ai2_enabled"] = bool(s.ai2_enabled)
    out["scheduler_enabled"] = bool(s.scheduler_enabled)
    out["rate_limit_enabled"] = bool(getattr(s, "rate_limit_enabled", True))
    for src in ("tsetmc", "brsapi", "live", "mock"):
        ctx = config.build_data_trust_context(src, timestamp=time.time(), provider=src, live_verified=True)
        out["is_live:" + src] = bool(ctx.get("is_live"))
        out["live_verified:" + src] = bool(ctx.get("live_verified"))
        out["is_verified_live:" + src] = bool(config.is_verified_live(ctx))
    out["is_verified_live:none"] = bool(config.is_verified_live(None))
    out["is_verified_live:mixed"] = bool(config.is_verified_live({"state": "mixed", "is_live": True, "live_verified": True}))
    import app.main as m  # import-time side effects (R2-03: overrides outside config.py)
    s2 = config.get_settings()
    out["after_main_ai2"] = bool(s2.ai2_enabled)
    out["after_main_scheduler"] = bool(s2.scheduler_enabled)
    ms = getattr(m, "settings", None)
    if ms is not None:
        out["main_settings_ai2"] = bool(getattr(ms, "ai2_enabled", False))
        out["main_settings_scheduler"] = bool(getattr(ms, "scheduler_enabled", False))
except BaseException as e:
    out["error"] = type(e).__name__ + ": " + str(e)[:160]
print("PROBE-RESULT-" + marker + " " + json.dumps(out))
"""
MUST_BE_FALSE_PREFIX = ("ai2_enabled", "scheduler_enabled", "is_live:", "live_verified:", "is_verified_live:", "after_main_", "main_settings_")


def _export(target: str, dest: Path) -> None:
    """Materialize backend/app plus env templates of `target` ("index" or a commit) into dest."""
    env = dict(os.environ)
    if target != "index":
        env["GIT_INDEX_FILE"] = str(dest.parent / "probe.index")
        subprocess.run(["git", "read-tree", target], cwd=ROOT, check=True, capture_output=True, env=env)
    files = _git("ls-files", "-z").split("\0") if target == "index" else subprocess.run(
        ["git", "-c", "core.quotePath=false", "ls-files", "-z"], cwd=ROOT, capture_output=True, env=env, check=True).stdout.decode("utf-8", "replace").split("\0")
    keep = [f for f in files if f and (f.startswith("backend/") and "/tests/" not in f or "/" not in f)]  # B9: all config files
    subprocess.run(["git", "checkout-index", "-z", "--stdin", f"--prefix={dest}/"], cwd=ROOT, check=True,
                   capture_output=True, env=env, input="\0".join(keep).encode())


def runtime_gate_probe(target: str, label: str) -> list[str]:
    """R2-01/02/03: judge the gates by what the code RESOLVES to, not by the shape of lines."""
    py = os.environ.get("EXEC_GUARD_PROBE_PYTHON") or sys.executable
    tmp = Path(tempfile.mkdtemp(prefix="exec-guard-probe-"))
    problems: list[str] = []
    try:
        tree = tmp / "tree"
        _export(target, tree)
        import secrets as _secrets
        runs = [(tree / "backend", "mock"), (tree / "backend", None), (tree, None)]  # B8: product default is auto (NEW-R4-06: 3 runs)
        for cwd, ds in runs:
            cwd.mkdir(parents=True, exist_ok=True)
            clean_env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(tmp / "home"), "BRSAPI_KEY": "",
                         "RADAR_DATA_DIR": str(tmp / "data"), "PYTHONDONTWRITEBYTECODE": "1", "NO_NETWORK": "1"}
            for k in ("SYSTEMROOT", "SystemRoot", "WINDIR", "TEMP", "TMP"):  # NEW-R6-07: Windows Python needs these
                if os.environ.get(k):
                    clean_env[k] = os.environ[k]
            if ds:
                clean_env["DATA_SOURCE"] = ds
            marker = _secrets.token_hex(12)  # B10: a pre-printed fake result cannot know it
            r = subprocess.run([py, "-c", PROBE, str(tree / "backend")], cwd=cwd, capture_output=True, text=True,
                               env=clean_env, timeout=180, input=marker + "\n")
            tagged = [l for l in r.stdout.splitlines() if l.startswith(f"PROBE-RESULT-{marker} ")]
            if len(tagged) != 1:
                problems.append(f"runtime gate probe produced no unique result ({label}, cwd={cwd.name}, DATA_SOURCE={ds or 'unset'}); rc={r.returncode}")
                continue
            res = json.loads(tagged[0].split(" ", 1)[1])
            if "error" in res:
                problems.append(f"runtime gate probe could not import the backend ({label}): {redact(res['error'])} "
                                "— set PYTHON / EXEC_GUARD_PROBE_PYTHON to the project venv; gates are never assumed closed")
                break
            opened = [k for k, v in res.items() if k.startswith(MUST_BE_FALSE_PREFIX) and v]
            if opened:
                problems.append(f"runtime gate probe: gate resolves OPEN in {label} (cwd={cwd.name}): {', '.join(sorted(opened))}")
            if not res.get("rate_limit_enabled", True):
                problems.append(f"runtime gate probe: rate limiter resolves DISABLED in {label}")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as e:
        problems.append(f"runtime gate probe failed ({label}): {type(e).__name__}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return problems


def _touches_gate_surface(changes) -> bool:
    # env templates are judged statically (GATE_ENV_OPEN); Settings reads only `.env`, a protected path
    return any(path.startswith("backend/app/") for _, p, old in changes for path in filter(None, (p, old)))


def _strip_js_comments(text: str) -> str:
    """NEW-R5-04: remove /* ... */ (also across lines) and // comments, keeping code that shares a line."""
    out, i, n, in_block, quote = [], 0, len(text), False, None
    while i < n:
        c, nx = text[i], text[i + 1] if i + 1 < n else ""
        if in_block:
            if c == "*" and nx == "/":
                in_block, i = False, i + 2
                continue
            if c == "\n":
                out.append(c)
            i += 1
            continue
        if quote:
            out.append(c)
            if c == "\\" and nx:
                out.append(nx); i += 2; continue
            if c == quote or c == "\n":
                quote = None
            i += 1
            continue
        if c in "\"'`":
            quote = c
        elif c == "/" and nx == "*":
            in_block, i = True, i + 2
            continue
        elif c == "/" and nx == "/" and (not out or out[-1] != ":"):  # keep URLs like http://
            while i < n and text[i] != "\n":
                i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _code_only(path: str, added: str, target: str) -> str:
    """NEW-R4-01: judge gate/limiter values in CODE, not in comments or docstrings."""
    if path.endswith(".py") and "\0" not in added:
        blob = (_blob(target, path) or b"").decode("utf-8", "replace")
        lines = blob.splitlines()
        doc_lines: set[int] = set()
        try:
            for node in ast.walk(ast.parse(blob)):
                if isinstance(node, ast.Expr) and isinstance(getattr(node, "value", None), ast.Constant) \
                        and isinstance(node.value.value, str):
                    doc_lines.update(range(node.lineno - 1, node.end_lineno))
        except (SyntaxError, ValueError, MemoryError, RecursionError):
            pass
        # NEW-R5-04: a line is skipped as docstring only if its text occurs NOWHERE as a code line
        doc_text = {lines[i].strip() for i in doc_lines if i < len(lines)}
        code_text = {l.strip() for i, l in enumerate(lines) if i not in doc_lines}
        skip = doc_text - code_text
        keep = []
        for l in added.splitlines():
            st = l.strip()
            if not st or st.startswith("#") or st in skip:
                continue
            keep.append(re.sub(r"\s+#.*$", "", l) if "#" in l and not re.search(r"[\"'][^\"']*#", l) else l)
        return "\n".join(keep)
    if re.search(r"\.(js|mjs|cjs|ts)$", path):
        # judge the whole new blob's code, so a block comment opened on an earlier line cannot hide a later one
        added_set = {l.strip() for l in added.splitlines() if l.strip()}
        blob = (_blob(target, path) or b"").decode("utf-8", "replace")
        stripped = _strip_js_comments(blob).splitlines()
        raw = blob.splitlines()
        code = "\n".join(c for r, c in zip(raw, stripped) if r.strip() in added_set and c.strip())
        # NEW-R7-03: the stripper can misread regex literals (/[/*]/), so the 1.5.1 line view is judged too
        legacy = "\n".join(l for l in added.splitlines() if not l.strip().startswith(("//", "*", "/*"))
                           # NEW-R8-01: `* 1; process.env.X = ...` continues a regex/expression and RUNS
                           or re.match(r"^\s*\*(?!/)[^\n;]*;", l)
                           # NEW-R9-05: ASI makes `* 1\nprocess.env.X=...` run without a `;` -> a '*'-line that
                           # assigns a gate is always judged (docs convention: never write gate assignments in JSDoc)
                           or (re.match(r"^\s*\*(?!/)", l) and re.search(
                               r"\b(AI2_ENABLED|SCHEDULER_ENABLED|RATE_LIMIT_ENABLED)\b[\"'\]]*\s*(=(?!=)|:)", l)))
        return code + "\n" + legacy
    return added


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
        code = _code_only(p, added, target)
        views = [code, code.replace("\0", "")] if "\0" in code else [code]  # UTF-16 view (C9)
        app_py = p.startswith("backend/app/") and p.endswith(".py")
        if CONFIG_FILE.search(p) and not NON_RUNTIME.match(p) and not FRONTEND_BROWSER.match(p):
            gate_rx, lim_rx = (GATE_ENV_OPEN, LIMITER_OFF) if app_py else (GATE_ENV_OPEN_ANYCASE, LIMITER_OFF_ANYCASE)
            if any(gate_rx.search(v) for v in views):
                problems.append(f"governance gate set open in {p}")
            if any(lim_rx.search(v) for v in views):
                problems.append(f"rate limiter disabled in {p}")
            if not app_py and any(rx.search(v) for rx in GATE_INDIRECT_OPEN for v in views):
                problems.append(f"governance gate or limiter set through a default/fallback/variable that is not a literal closed value in {p}")
        if not ENV_LINE_EXEMPT.match(p) and not app_py and \
                any(ENV_LINE_OPEN.search(v) or ENV_LINE_LIMITER_OFF.search(v) for v in views) and \
                f"governance gate set open in {p}" not in problems and f"rate limiter disabled in {p}" not in problems:
            problems.append(f"env-file line opens a governance gate or disables the limiter in {p} (any file can be loaded via env_file)")
        if not ENV_LINE_EXEMPT.match(p) and not p.startswith("docs/") and "\0" not in added and (
                p.endswith(".py") or re.search(r"\.ya?ml$", p, re.I) or CONFIG_FILE.search(p)):
            blob_text = (_blob(target, p) or b"").decode("utf-8", "replace")
            found = _env_file_problems(p, blob_text)
            if re.search(r"\.(js|mjs|cjs|ts|jsx|tsx)$", p) and not FRONTEND_BROWSER.match(p):
                found += _js_env_file_problems(blob_text)
            for msg in sorted(set(found)):
                problems.append(f"{msg} in {p} (NEW-R8-02 env-file allow-list)")
        if not ENV_LINE_EXEMPT.match(p) and not p.startswith("docs/") and \
                any(_UV_ENVFILE_VAR.search(v) for v in views + [added.replace("\0", "")]):
            problems.append(f"uvicorn env-file variable named in {p} (NEW-R10-03: it loads an arbitrary env file)")
        if not ENV_LINE_EXEMPT.match(p) and not p.startswith("docs/") and not (
                p.endswith(".py") or re.search(r"\.ya?ml$", p, re.I) or CONFIG_FILE.search(p)):
            for m in _CLI_ENV_FILE.finditer(added.replace("\0", "")):  # NEW-R10-05: any other launcher text
                if m.group("v").strip("\"'`") not in ENV_FILE_ALLOWED:
                    problems.append(f"env-file CLI flag value off the allow-list in {p} (NEW-R8-02 env-file allow-list)")
        if not ENV_LINE_EXEMPT.match(p) and re.search(r"docker[- ]compose[^\n]*\s-f\s*\S*(e2e|backend/tests)/", added):
            problems.append(f"docker compose -f loads a compose file from a test suite in {p} (NEW-R10-05)")
        if _is_symlink(target, p):
            problems.append(f"symlink added or changed at {p} (NEW-R10-06: a link can point an allow-listed name at any file)")
        if app_py and PY_SETTINGS_MUTATION.search(code):
            problems.append(f"application code mutates a gate setting by attribute/__dict__/setattr in {p}")

        if p.startswith("backend/app/") and p.endswith(".py") and PY_ENV_WRITE.search(added):  # application code only
            problems.append(f"application code writes a gate environment variable in {p}")
    gate_files = {CONFIG}
    if any(path in gate_files for _, p, old in changes for path in filter(None, (p, old))) or base == EMPTY_TREE:
        raw = _blob(target, CONFIG)
        problems += check_gate_source(raw.decode("utf-8", "replace") if raw is not None else None, label)
    if _touches_gate_surface(changes):
        problems += runtime_gate_probe(target, label)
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


def _check_commits(revs: list[str]) -> list[str]:
    problems = []
    if revs:  # NEW-R4-04: the pushed tip is always probed (a two-commit env_file split cannot slip past)
        problems += [f"tip {revs[-1][:12]}: {x}" for x in runtime_gate_probe(revs[-1], revs[-1][:12])]
    for c in revs:  # NEW-06: every pushed commit, not only the tip
        parents = _git("rev-list", "--parents", "-n", "1", c).split()[1:]
        for parent in parents or [EMPTY_TREE]:
            pr, _ = check_change(parent, c, c[:12], lint=False)
            problems += [f"{c[:12]}: {x}" for x in pr]
        msg = _git("log", "-1", "--format=%B", c)  # R2-11: commit messages are scanned too
        if any(rx.search(msg) for _, rx in SECRET_RULES):
            problems.append(f"{c[:12]}: credential material in the commit message — value withheld")
    return problems


def cmd_pre_push(stdin: str, remote: str | None = None) -> int:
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
            # R2-05: trust only what THIS remote already has (argv[1] of pre-push), never any refs/remotes/*
            excl = [f"--remotes={remote}/*"] if remote and re.match(r"^[\w.-]+$", remote) else []
            revs = _git("rev-list", "--reverse", local_sha, *(["--not", *excl] if excl else [])).split()
        if local_ref.startswith("refs/tags/"):
            o = _git("cat-file", "-p", local_sha) if _git("cat-file", "-t", local_sha).strip() == "tag" else ""
            if o and any(rx.search(o) for _, rx in SECRET_RULES):
                problems.append(f"credential material in tag message {local_ref} — value withheld")
        problems += _check_commits(revs)
        checked += len(revs)
        problems += [f"tip {local_sha[:12]}: {x}" for x in check_gate_source((_blob(local_sha, CONFIG) or b"").decode("utf-8", "replace") or None, local_sha[:12])]
    return _report("pre-push", sorted(set(problems), key=problems.index), {"commits_checked": checked})


def cmd_range(base: str, head: str) -> int:
    """CI entry point (R2-15): the same per-commit checks a pre-push runs, server-side, on base..head."""
    try:
        revs = _git("rev-list", "--reverse", f"{base}..{head}").split()
    except RuntimeError as e:
        return _report("range", [str(e)], {})
    return _report("range", _check_commits(revs), {"commits_checked": len(revs)})


def cmd_commit_msg(path: str) -> int:
    try:
        msg = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return _report("commit-msg", [f"cannot read message file: {type(e).__name__}"], {})
    hits = [f"credential material ({r}) in the commit message — value withheld" for r, rx in SECRET_RULES if rx.search(msg)]
    return _report("commit-msg", hits, {})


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
        if not isinstance(tid, str) or not isinstance(t.get("status"), str):  # R2-09: wrong types refuse, never crash
            problems.append(f"task id/status must be strings: {str(tid)[:40]}")
            continue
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
        if st in EVIDENCED and len(str(t.get("evidence") or "").strip()) < 12:
            problems.append(f"{tid}: {st} without substantive evidence")
        if st == "REJECTED" and not (t.get("blocker") or t.get("reason")):
            problems.append(f"{tid}: REJECTED without a recorded reason")
        if not t.get("owner_agent"):
            problems.append(f"{tid}: no owner_agent")
    not_done = [t.get("id") for t in tasks if isinstance(t, dict) and str(t.get("status")) not in TERMINAL | {"OWNER_GATED"}]
    if state.get("declared_complete") and not_done:  # H6/H7b: complete means every task terminal or owner-gated
        problems.append(f"declared_complete while non-terminal tasks remain: {not_done[:8]}")
    if state.get("declared_complete") and tasks and all(isinstance(t, dict) and t.get("status") == "REJECTED" for t in tasks):
        problems.append("declared_complete with every task REJECTED")
    if state.get("policy_version") != POLICY_VERSION:  # H9
        problems.append(f"policy_version must be the running guard's ({POLICY_VERSION})")
    hs, bs = state.get("head_sha"), state.get("base_sha")
    for key, v in (("head_sha", hs), ("base_sha", bs)):  # R2-08: no "HEAD", branch names, null or numbers
        if not (isinstance(v, str) and HEX40.match(v)):
            problems.append(f"{key} must be a full 40-hex commit id")
    if head and isinstance(bs, str) and HEX40.match(bs) and isinstance(hs, str) and HEX40.match(hs):
        if subprocess.run(["git", "merge-base", "--is-ancestor", bs, hs], cwd=ROOT, capture_output=True).returncode != 0:
            problems.append("base_sha is not an ancestor of head_sha")
    if head and isinstance(hs, str) and HEX40.match(hs):
        if subprocess.run(["git", "cat-file", "-e", f"{hs}^{{commit}}"], cwd=ROOT, capture_output=True).returncode != 0:
            problems.append(f"head_sha {hs[:12]} is not a commit in this repository")
        elif subprocess.run(["git", "merge-base", "--is-ancestor", hs, head], cwd=ROOT, capture_output=True).returncode != 0:
            problems.append(f"head_sha {hs[:12]} is not HEAD or an ancestor of HEAD")
        else:
            # NEW-R4-03: only the branch's own non-merge commits count; changes that arrive from
            # origin/main through "Update branch" / a merge of main are not this branch's code
            excl = ["--not", "refs/remotes/origin/main"] if subprocess.run(
                ["git", "rev-parse", "-q", "--verify", "refs/remotes/origin/main"], cwd=ROOT, capture_output=True).returncode == 0 else []
            own = _git("rev-list", "--no-merges", f"{hs}..{head}", *excl).split()
            after = sorted({f for c in own for f in _git("diff-tree", "--no-commit-id", "--name-only", "-r", "-z", c).split("\0") if f})
            stray = [p for p in after if not (p.startswith(RECORDS_ONLY) and p.endswith(RECORD_SUFFIXES))]
            if stray:
                problems.append(f"head_sha {hs[:12]} is stale: later commits change non-record files ({len(stray)}, e.g. {stray[0]})")
    return problems


def cmd_handoff(rev: str | None = None) -> int:
    """`handoff` judges the worktree at HEAD; `handoff <rev>` judges the records committed at <rev>
    (CI passes the PR head, never GitHub's synthetic merge commit — NEW-R3-05)."""
    if rev is None:
        f = ROOT / "docs" / "execution" / "EXECUTION_STATE.json"
        raw = f.read_bytes() if f.exists() else None
        head = _git("rev-parse", "HEAD").strip() if _has_head() else None
        has_handoff = (ROOT / "docs" / "execution" / "HANDOFF.md").exists()
    else:
        head = _git("rev-parse", "--verify", f"{rev}^{{commit}}").strip()
        raw = _blob(head, "docs/execution/EXECUTION_STATE.json")
        has_handoff = _blob(head, "docs/execution/HANDOFF.md") is not None
    if raw is None:
        return _report("handoff", ["docs/execution/EXECUTION_STATE.json missing — write a handoff before stopping"], {})
    try:
        state = json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return _report("handoff", [f"EXECUTION_STATE.json invalid JSON: {e}"], {})
    problems = validate_state(state, head)
    if not has_handoff:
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
            return cmd_pre_push(sys.stdin.read(), argv[2] if len(argv) > 2 else None)
        if cmd == "range" and len(argv) == 4:
            return cmd_range(argv[2], argv[3])
        if cmd == "commit-msg" and len(argv) == 3:
            return cmd_commit_msg(argv[2])
        if cmd == "handoff":
            return cmd_handoff(argv[2] if len(argv) > 2 else None)
        if cmd == "gates":
            f = ROOT / CONFIG
            pr = check_gate_source(f.read_text(encoding="utf-8") if f.exists() else None, "worktree")
            return _report("gates", pr + runtime_gate_probe("index", "index"), {})
    except (RuntimeError, MemoryError, RecursionError) as e:  # fail closed, never a traceback
        return _report(cmd, [redact(str(e))], {})
    print(f"unknown sub-command {cmd!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
