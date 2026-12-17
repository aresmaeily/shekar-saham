"""EXEC lifecycle guard (scripts/exec_guard.py, EXEC-GUARD-1.3.0) — adversarial tests.

Each case runs the guard against a real scratch git repository carrying the real
backend/app/core/config.py. Covers the 2026-12-11 findings G1-G7 and the
2026-12-14 independent-QA findings NEW-01..NEW-12 (round 1 rejected 1.1.0) and
R2-01..R2-15 (round 2 rejected 1.2.0). Behavioural gate tests copy the real backend/app.
Fake credentials are assembled at runtime so this file never matches the guard.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess as sp
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("exec_guard", ROOT / "scripts" / "exec_guard.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)  # type: ignore[union-attr]

CFG = (ROOT / "backend" / "app" / "core" / "config.py").read_text(encoding="utf-8")
Z = "0" * 40
GHP = "gh" + "p_" + "L" * 36
AIZA_DASH = "AI" + "za" + "b" * 34 + "-"
D5 = "-" * 5


class Repo:
    def __init__(self, path: Path, monkeypatch, full_backend: bool = False):
        self.p = path
        if full_backend:
            import shutil
            shutil.copytree(ROOT / "backend" / "app", path / "backend" / "app",
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        else:
            (path / "backend" / "app" / "core").mkdir(parents=True)
            (path / "backend" / "app" / "core" / "config.py").write_text(CFG, encoding="utf-8")
        own = path / "docs" / "governance" / "amendment_sources_2026-10-02"
        own.mkdir(parents=True)
        (own / "roadmap.md").write_text("owner text\n", encoding="utf-8")
        self.git("init", "-q")
        self.git("add", "-A")
        self.commit("base")
        monkeypatch.setattr(g, "ROOT", path)

    def git(self, *a: str) -> str:
        return sp.run(["git", *a], cwd=self.p, check=True, capture_output=True, text=True).stdout

    def commit(self, msg: str) -> str:
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--no-verify", "-m", msg)
        return self.git("rev-parse", "HEAD").strip()

    def write(self, rel: str, data, stage: bool = True) -> None:
        f = self.p / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        (f.write_bytes if isinstance(data, bytes) else lambda d: f.write_text(d, encoding="utf-8"))(data)
        if stage:
            self.git("add", "-f", "--", rel)


def run(fn, capsys, *a):
    rc = fn(*a)
    out = capsys.readouterr().out
    return rc, json.loads(out), out


@pytest.fixture
def repo(tmp_path, monkeypatch):
    return Repo(tmp_path / "r", monkeypatch)


@pytest.fixture
def full(tmp_path, monkeypatch):
    return Repo(tmp_path / "f", monkeypatch, full_backend=True)


# ---- G1 / NEW-01 / verified / trust label --------------------------------------------------
def test_G1_staged_gate_flip_refused_even_if_worktree_restored(repo, capsys):
    repo.write("backend/app/core/config.py", CFG.replace('"AI2_ENABLED", "0"', '"AI2_ENABLED", "1"'))
    repo.write("backend/app/core/config.py", CFG, stage=False)
    rc, out, _ = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("AI2_ENABLED" in p for p in out["problems"])


def test_G1_clean_index_passes_with_dirty_worktree(repo, capsys):
    repo.write("notes.txt", "ok\n")
    repo.write("backend/app/core/config.py", CFG.replace('"SCHEDULER_ENABLED", "0"', '"SCHEDULER_ENABLED", "1"'), stage=False)
    assert run(g.cmd_pre_commit, capsys)[0] == 0


@pytest.mark.parametrize("mutate", [
    lambda c: c.replace('ai2_enabled: bool = _env_bool("AI2_ENABLED", "0")',
                        'ai2_enabled: bool = _env_bool("AI2_ENABLED", "0")\n    ai2_enabled: bool = True'),
    lambda c: c.replace('ai2_enabled: bool = _env_bool("AI2_ENABLED", "0")',
                        '# ai2_enabled: bool = _env_bool("AI2_ENABLED", "0")\n    ai2_enabled: bool = _env_bool("AI2_ENABLED", "1")'),
    lambda c: c.replace('scheduler_enabled: bool = _env_bool("SCHEDULER_ENABLED", "0")',
                        'scheduler_enabled: bool = _env_bool("SCHEDULER_ENABLED", default="0") or True'),
    lambda c: c.replace("    verified = False\n", "    verified = False\n    verified = True\n"),
    lambda c: c.replace("    verified = False\n", "    verified = bool(live_verified)\n"),
], ids=["override-line", "commented-pin", "or-true", "verified-reassigned", "verified-from-arg"])
def test_NEW01_gate_pin_bypasses_refused(repo, capsys, mutate):
    new = mutate(CFG)
    assert new != CFG
    repo.write("backend/app/core/config.py", new)
    assert run(g.cmd_pre_commit, capsys)[0] == 1


def test_trust_label_must_stay_synthetic_or_paper(repo, capsys):
    repo.write("backend/app/api/x.py", 'P = {"data_trust' + '_label": "LIVE"}\n')  # split so this file is not flagged
    rc, out, _ = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and "SYNTHETIC_OR_PAPER" in out["problems"][0]


# ---- secrets: G4 / G5 / G7 / NEW-02 / NEW-03 / NEW-04 / NEW-07 -----------------------------
def test_G4_unchanged_historical_line_not_reflagged(repo, capsys):
    repo.write("fx.py", "FAKE = 'sk-" + "a" * 40 + "'\n")
    repo.commit("fixture")
    repo.write("fx.py", "FAKE = 'sk-" + "a" * 40 + "'\n# comment\n")
    assert run(g.cmd_pre_commit, capsys)[0] == 0
    repo.write("fx.py", "FAKE = 'sk-" + "a" * 40 + "'\nNEW = 'AKIA" + "B" * 16 + "'\n")
    assert run(g.cmd_pre_commit, capsys)[0] == 1


@pytest.mark.parametrize("name", [".env.example", ".env.sample", ".env.template"])
def test_G5_env_templates(repo, capsys, name):
    repo.write(name, "BRSAPI_KEY=\nDB_PASSWORD=changeme\nAPI_TOKEN=<your-token>\nHOST=127.0.0.1\n")
    assert run(g.cmd_pre_commit, capsys)[0] == 0
    repo.write(name, "DB_PASSWORD=Xk9#pQ2vL7mN4tR8\n")
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and "Xk9#" not in raw


@pytest.mark.parametrize("name", [".env", "backend/.env", ".env.local", ".env.production", ".ENV"])
def test_G5_real_env_files_refused(repo, capsys, name):
    repo.write(name, "X=1\n")
    assert run(g.cmd_pre_commit, capsys)[0] == 1


@pytest.mark.parametrize("text", [
    D5 + "BEGIN RSA PRIVATE KEY" + D5, D5 + "BEGIN OPENSSH PRIVATE KEY" + D5, D5 + "BEGIN PRIVATE KEY" + D5,
    D5 + "BEGIN ENCRYPTED PRIVATE KEY" + D5, D5 + "BEGIN PGP PRIVATE KEY BLOCK" + D5,
    "k='AI" + "za" + "x" * 35 + "'", AIZA_DASH, "AI" + "za" + "c" * 34 + "_", GHP, "gh" + "s_" + "Q" * 36,
    "github" + "_pat_" + "A" * 70, "sk-" + "proj-" + "z" * 40, "sk-" + "ant-" + "y" * 40, "AK" + "IA" + "C" * 16,
    "xo" + "xb-" + "1" * 24, "123456789:AA" + "h" * 33,
])
def test_G7_NEW07_key_formats(text):
    assert g.scan_text_for_secrets("f", text), text


def test_NEW02_binary_and_nodiff_files_scanned(repo, capsys):
    repo.write("blob.bin", b"\x00\x01" + GHP.encode() + b"\xff\x00")
    rc, _, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and GHP not in raw
    repo.git("rm", "-q", "--cached", "blob.bin")
    repo.write(".gitattributes", "*.txt -diff\n")
    repo.write("hidden.txt", f"t={GHP}\n")
    assert run(g.cmd_pre_commit, capsys)[0] == 1


def test_NEW03_non_ascii_names_scanned_and_protected(repo, capsys):
    repo.write("یادداشت.txt", f"t={GHP}\n")
    assert run(g.cmd_pre_commit, capsys)[0] == 1
    repo.git("rm", "-q", "--cached", "یادداشت.txt")
    repo.write("data/ش.db", b"SQLite format 3\x00")
    rc, out, _ = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("data/ش.db" in p for p in out["problems"])


def test_NEW04_secret_never_printed_even_via_pyflakes(repo, capsys):
    repo.write("leak.py", f"x = {GHP}\n")
    rc, _, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and GHP not in raw
    repo.write("leak.py", f"x = ( {GHP}\n")  # syntax error echoes the source line
    rc, _, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and GHP not in raw


# ---- paths: NEW-05 / NEW-09 ----------------------------------------------------------------
@pytest.mark.parametrize("name", ["data/SHEKAR.DB", "data/shekar.db-journal", "data/x.sqlite-wal", "data/x.sqlite-shm",
                                  "data/backups/a.txt", "data/market_cache.json", "certs/site.PEM", "backend/data/x.db"])
def test_NEW09_protected_paths(repo, capsys, name):
    repo.write(name, b"x")
    assert run(g.cmd_pre_commit, capsys)[0] == 1


@pytest.mark.parametrize("op", ["rm", "mv", "symlink", "edit"])
def test_NEW05_owner_sources_immutable(repo, capsys, op):
    rel = "docs/governance/amendment_sources_2026-10-02/roadmap.md"
    if op == "rm":
        repo.git("rm", "-q", rel)
    elif op == "mv":
        repo.git("mv", rel, "docs/moved.md")
    elif op == "symlink":
        (repo.p / rel).unlink()
        (repo.p / rel).symlink_to("/etc/hostname")
        repo.git("add", "-A")
    else:
        repo.write(rel, "changed\n")
    rc, out, _ = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("immutable owner source" in p for p in out["problems"])


# ---- lint: G3 / NEW-10 ---------------------------------------------------------------------
def test_G3_NEW10_only_introduced_findings(repo, capsys):
    pytest.importorskip("pyflakes")
    repo.write("m.py", "import os\n")
    repo.commit("pre-existing unused import")
    repo.write("m.py", "import os\nX = 1\n")
    assert run(g.cmd_pre_commit, capsys)[0] == 0
    repo.write("m.py", "import os\nimport os\n")  # a second copy of an existing finding is new
    assert run(g.cmd_pre_commit, capsys)[0] == 1


def test_G3_missing_pyflakes_is_a_note_not_a_refusal(repo, capsys, monkeypatch):
    monkeypatch.setattr(g, "_pyflakes", lambda *a: None)
    repo.write("m.py", "X = 1\n")
    rc, out, _ = run(g.cmd_pre_commit, capsys)
    assert rc == 0 and out["notes"]


# ---- pre-push: G2 / G6 / NEW-06 / refs -----------------------------------------------------
def _push(repo, capsys, line: str):
    return run(g.cmd_pre_push, capsys, line + "\n", "origin")


def test_G2_NEW06_every_pushed_commit_is_checked(repo, capsys):
    base = repo.git("rev-parse", "HEAD").strip()
    repo.write("backend/app/core/config.py", CFG.replace('"AI2_ENABLED", "0"', '"AI2_ENABLED", "1"'))
    repo.commit("open (no-verify)")
    repo.write("backend/app/core/config.py", CFG)
    tip = repo.commit("close again")
    rc, out, _ = _push(repo, capsys, f"refs/heads/f {tip} refs/heads/f {base}")
    assert rc == 1 and out["commits_checked"] == 2


@pytest.mark.parametrize("payload", ["token", "db"])
def test_NEW06_no_verify_material_refused_at_push(repo, capsys, payload):
    base = repo.git("rev-parse", "HEAD").strip()
    if payload == "token":
        repo.write("a.py", f"T = '{GHP}'\n")
    else:
        repo.write("data/shekar.db", b"SQLite format 3\x00")
    repo.commit("sneak")
    repo.write("b.txt", "later\n")
    tip = repo.commit("tip clean")
    rc, _, raw = _push(repo, capsys, f"refs/heads/f {tip} refs/heads/f {base}")
    assert rc == 1 and GHP not in raw


def test_G6_unknown_remote_sha_needs_fetch(repo, capsys):
    tip = repo.git("rev-parse", "HEAD").strip()
    rc, out, _ = _push(repo, capsys, f"refs/heads/f {tip} refs/heads/f {'1234567890ab' * 3}1234")
    assert rc == 1 and "fetch first" in out["problems"][0] and "non-fast-forward" not in out["problems"][0]


@pytest.mark.parametrize("remote", ["refs/heads/main", "refs/heads/master", "refs/heads/release/web-rc1"])
def test_protected_refs_refused(repo, capsys, remote):
    tip = repo.git("rev-parse", "HEAD").strip()
    assert _push(repo, capsys, f"refs/heads/x {tip} {remote} {Z}")[0] == 1


def test_deletion_and_malformed_lines_refused(repo, capsys, monkeypatch):
    # ref logic only: the tip probe (NEW-R4-04) needs a full backend and is covered by the `full` tests
    monkeypatch.setattr(g, "runtime_gate_probe", lambda *a: [])
    tip = repo.git("rev-parse", "HEAD").strip()
    assert _push(repo, capsys, f"(delete) {Z} refs/heads/f {tip}")[0] == 1
    assert _push(repo, capsys, "garbage")[0] == 1
    repo.git("update-ref", "refs/remotes/origin/main", tip)  # history already on the remote
    repo.write("ok.txt", "fine\n")
    new = repo.commit("ok")
    rc, out, _ = _push(repo, capsys, f"refs/heads/x {new} refs/heads/exec/ok {Z}")
    assert rc == 0 and out["commits_checked"] == 1, out


# ---- handoff: NEW-08 -----------------------------------------------------------------------
def _state(head: str) -> dict:
    return {"repository": "r", "branch": "b", "base_sha": head, "head_sha": head, "resume_point": "x",
            "policy_version": g.POLICY_VERSION, "gates": dict(g.CLOSED_GATES),
            "tasks": [{"id": "T1", "status": "TESTED", "owner_agent": "A", "next_action": "CI", "evidence": "cmd -> 1 passed"},
                      {"id": "T2", "status": "OWNER_GATED", "owner_agent": "A", "next_action": "owner", "blocker": "Two-Key"}]}


def test_NEW08_handoff_state_validation(repo):
    head = repo.git("rev-parse", "HEAD").strip()
    assert g.validate_state(_state(head), head) == []
    cases = {
        "evidence": lambda s: s["tasks"][0].update(status="OPERATIONALLY_VERIFIED", evidence=""),
        "gates": lambda s: s["gates"].update(AI2_ENABLED="1"),
        "empty": lambda s: s.update(tasks=[]),
        "badsha": lambda s: s.update(head_sha="f" * 40),
        "HEAD-literal": lambda s: s.update(head_sha="HEAD"),
        "null-sha": lambda s: s.update(head_sha=None),
        "int-sha": lambda s: s.update(head_sha=12345),
        "bad-base": lambda s: s.update(base_sha="nope"),
        "policy": lambda s: s.update(policy_version="anything"),
        "list-id": lambda s: s["tasks"][0].update(id=["x"]),
        "list-status": lambda s: s["tasks"][0].update(status=["TESTED"]),
        "thin-evidence": lambda s: s["tasks"][0].update(evidence="."),
        "implemented-complete": lambda s: (s["tasks"].append({"id": "T4", "status": "IMPLEMENTED", "owner_agent": "A", "next_action": "test"}),
                                           s.update(declared_complete=True)),
        "complete": lambda s: (s["tasks"].append({"id": "T3", "status": "NOT_STARTED", "owner_agent": "A", "next_action": "x"}),
                               s.update(declared_complete=True)),
    }
    for name, mut in cases.items():
        s = _state(head)
        mut(s)
        assert g.validate_state(s, head), name
    assert g.validate_state({"tasks": "x"}, head)
    assert g.validate_state([1, 2], head) == ["EXECUTION_STATE must be a JSON object"]


def test_NEW08_stale_head_sha_after_code_commit(repo):
    old = repo.git("rev-parse", "HEAD").strip()
    repo.write("docs/execution/HANDOFF.md", "records only\n")
    after_records = repo.commit("records")
    assert g.validate_state(_state(old), after_records) == []
    repo.write("backend/app/x.py", "X = 1\n")
    after_code = repo.commit("code")
    assert any("stale" in p for p in g.validate_state(_state(old), after_code))


def test_no_traceback_on_git_failure(repo, capsys, monkeypatch):
    monkeypatch.setattr(g, "_has_head", lambda: True)
    monkeypatch.setattr(g, "_changes", lambda *a: (_ for _ in ()).throw(RuntimeError("git diff failed")))
    rc = g.main(["exec_guard.py", "pre-commit"])
    assert rc == 1 and json.loads(capsys.readouterr().out)["status"] == "REFUSED"


def test_R2H3_records_only_rule_refuses_code_under_records_path(repo):
    old = repo.git("rev-parse", "HEAD").strip()
    repo.write("docs/execution/test_smuggle.py", "def test_x():\n    pass\n")
    after = repo.commit("smuggle")
    assert any("stale" in p for p in g.validate_state(_state(old), after))


# ---- round 2: behavioural gate probe (R2-01 / R2-02 / R2-03) -------------------------------
def test_R2_unmodified_backend_probe_passes(full, capsys):
    full.write("backend/app/core/config.py", (full.p / "backend/app/core/config.py").read_text(encoding="utf-8") + "\n")
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 0, raw


@pytest.mark.parametrize("rel,old,new", [
    ("backend/app/core/config.py", '{"1", "true", "yes", "on"}', '{"0", "1", "true", "yes", "on"}'),  # A1 truth set
    ("backend/app/core/config.py", "def get_settings() -> Settings:\n    return Settings()",
     "def get_settings() -> Settings:\n    s = Settings()\n    object.__setattr__(s, 'ai2_enabled', True)\n    return s"),  # A4
    ("backend/app/core/config.py", "def get_settings() -> Settings:\n    return Settings()",
     "def get_settings() -> Settings:\n    s = Settings()\n    s.__dict__['scheduler_enabled'] = True\n    return s"),  # A5
    ("backend/app/core/config.py", '        "live_verified": verified,', '        "live_verified": True,'),  # A9
    ("backend/app/core/config.py", "    is_live = verified\n", "    is_live = True\n"),  # A10
    ("backend/app/core/config.py", "    if not isinstance(data_trust, dict):\n        return False\n",
     "    if not isinstance(data_trust, dict):\n        return False\n    return bool(data_trust)\n"),  # NEW-R3-01 / B3
    ("backend/app/core/config.py", "def get_settings() -> Settings:\n    return Settings()",
     "def get_settings() -> Settings:\n    s = Settings()\n    if s.data_source != 'mock':\n        object.__setattr__(s, 'ai2_enabled', True)\n    return s"),  # B8
])
def test_R2_01_02_behavioural_gate_bypasses_refused(full, capsys, rel, old, new):
    src = (full.p / rel).read_text(encoding="utf-8")
    assert old in src, old
    full.write(rel, src.replace(old, new, 1))
    rc, out, _ = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("OPEN" in p or "not closed" in p or "assign" in p for p in out["problems"]), out


def test_R2_03_override_in_main_py_refused(full, capsys):
    rel = "backend/app/main.py"
    src = (full.p / rel).read_text(encoding="utf-8")
    full.write(rel, src + "\nfrom app.core.config import get_settings as _g\nobject.__setattr__(_g(), 'ai2_enabled', True)\n")
    rc, out, _ = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("after_main_ai2" in p for p in out["problems"]), out


@pytest.mark.parametrize("rel,text", [(".env.example", "AI2_ENABLED=1\n"), ("docker-compose.yml", 'env:\n  SCHEDULER_ENABLED: "1"\n'),
                                      (".github/workflows/x.yml", "env:\n  RATE_LIMIT_ENABLED: 0\n")])
def test_R2_03_gates_opened_outside_python_refused(repo, capsys, rel, text):
    repo.write(rel, text)
    assert run(g.cmd_pre_commit, capsys)[0] == 1


def test_R2_03_app_code_env_write_refused(repo, capsys):
    repo.write("backend/app/services/x.py", 'import os\nos.environ["AI2_ENABLED"] = "1"\n')
    rc, out, _ = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("writes a gate environment variable" in p for p in out["problems"])


def test_R2_04_annotated_trust_label_refused_fstring_allowed(repo, capsys):
    repo.write("backend/app/engines/y.py", "class C:\n    data_trust" + "_label: str = 'VERIFIED_LIVE'\n")
    assert any("SYNTHETIC_OR_PAPER" in p for p in run(g.cmd_pre_commit, capsys)[1]["problems"])
    repo.git("rm", "-q", "--cached", "backend/app/engines/y.py")
    repo.write("docs/z.py", "c = 1\nmsg = f\"data_trust" + "_label='{c}'\"\n")
    assert run(g.cmd_pre_commit, capsys)[0] == 0


# ---- round 2: secrets ----------------------------------------------------------------------
def test_R2_06_utf16_file_scanned(repo, capsys):
    repo.write("ps.txt", ("GITHUB_TOKEN=" + GHP + "\r\n").encode("utf-16-le"))
    rc, _, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and GHP not in raw


@pytest.mark.parametrize("line", ["BRSAPI_KEY=0f3a9c7d2e1b4a5f6c7d8e9f0a1b2c3d", "DB_PASSWORD=none_Xk9pQ2vL", "API_TOKEN=true-9f8e7d6c",
                                  "DATABASE_URL=postgres://u:Pw9xYz@db:5432/x"])
def test_R2_07_env_template_prefix_placeholders_refused(repo, capsys, line):
    repo.write(".env.example", line + "\n")
    rc, _, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and line.split("=", 1)[1][-6:] not in raw


def test_R2_10_escaped_newline_token(repo, capsys):
    repo.write("log.json", '{"log":"line1\\n' + GHP + '"}\n')
    assert run(g.cmd_pre_commit, capsys)[0] == 1


def test_R2_11_secret_in_file_name_and_commit_message(repo, capsys, tmp_path):
    repo.write(GHP + ".txt", "x\n")
    rc, _, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and GHP not in raw
    m = tmp_path / "msg"
    m.write_text("fix: token " + GHP + "\n", encoding="utf-8")
    rc, _, raw = run(g.cmd_commit_msg, capsys, str(m))
    assert rc == 1 and GHP not in raw


@pytest.mark.parametrize("name", ["data/shekar.db.bak", "data/shekar.db.gz", "data/dump.sql", "data/shekar.db.1", ".envrc", "secrets.env",
                                  "backend/prod.env"])
def test_R2_12_more_protected_paths(repo, capsys, name):
    repo.write(name, b"x")
    assert run(g.cmd_pre_commit, capsys)[0] == 1


# ---- round 2: push range trusts only the target remote (R2-05) -----------------------------
def test_R2_05_other_remote_refs_are_not_trusted(repo, capsys):
    repo.write("a.py", f"T = '{GHP}'\n")
    bad = repo.commit("secret (no-verify)")
    repo.git("update-ref", "refs/remotes/mirror/zz", bad)
    rc, out, raw = run(g.cmd_pre_push, capsys, f"refs/heads/f {bad} refs/heads/f {Z}\n", "origin")
    assert rc == 1 and out["commits_checked"] >= 1 and GHP not in raw


def test_R2_09_pathological_config_fails_closed_with_reason():
    probs = g.check_gate_source("x = " + "-" * 300000 + "1\n", "t")
    assert probs and "parse" in probs[0]


def test_range_subcommand_checks_each_commit(repo, capsys):
    base = repo.git("rev-parse", "HEAD").strip()
    repo.write("a.py", f"T = '{GHP}'\n")
    repo.commit("bad")
    repo.write("b.txt", "y\n")
    tip = repo.commit("tip")
    rc, out, _ = run(g.cmd_range, capsys, base, tip)
    assert rc == 1 and out["commits_checked"] == 2


def test_repository_execution_state_passes_handoff_guard(capsys):
    """R2-13 / NEW-R3-05 / NEW-R4-03: the shipped records must pass the guard.
    Subject = $EXEC_GUARD_SUBJECT (CI sets the PR head) else HEAD. On CI push events records are not
    judged here (squash/rebase merges to main cannot carry a records commit; PRs are where they are
    judged). On a code commit the records may lag by exactly that commit — and are still validated."""
    import os
    if not (ROOT / ".git").exists() or not (ROOT / "docs/execution/EXECUTION_STATE.json").exists():
        pytest.skip("not a git checkout with execution records")
    if os.environ.get("GITHUB_EVENT_NAME") == "push":
        pytest.skip("CI push event: records are judged on the pull request (recorded, not silent)")
    live = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(live)  # fresh module: ROOT is the real repository, not a scratch repo
    target = live._git("rev-parse", os.environ.get("EXEC_GUARD_SUBJECT") or "HEAD").strip()
    files = live._git("diff-tree", "--no-commit-id", "--name-only", "-r", "-z", target).split("\0")
    is_code_commit = any(f and not (f.startswith(live.RECORDS_ONLY) and f.endswith(live.RECORD_SUFFIXES)) for f in files)
    if not is_code_commit:
        assert live.cmd_handoff(target) == 0, capsys.readouterr().out
        return
    raw = live._blob(target, "docs/execution/EXECUTION_STATE.json")
    assert raw is not None, "execution records missing at the subject commit"
    state = json.loads(raw.decode("utf-8"))
    hs = state.get("head_sha", "")
    assert isinstance(hs, str) and live.HEX40.match(hs), "head_sha must be a 40-hex commit id"
    parents = live._git("rev-list", "--parents", "-n", "1", target).split()[1:]
    assert parents, "a root commit cannot carry lagging records"
    lag = [p for _, p, _ in live._changes(hs, parents[0]) if not (p.startswith(live.RECORDS_ONLY) and p.endswith(live.RECORD_SUFFIXES))]
    assert not lag, f"records lag more than the current code commit: {lag[:3]}"
    probs = [x for x in live.validate_state(state, parents[0]) if "stale" not in x]  # round-4 weakness 1
    assert not probs, probs


@pytest.mark.parametrize("rel,text", [
    ("Dockerfile", "ENV AI2_ENABLED 1\n"), (".env.example", "AI2_ENABLED=y\n"), ("deploy/run.env.example", "SCHEDULER_ENABLED=t\n"),
    (".env.sample", "RATE_LIMIT_ENABLED=f\n"), ("scripts/start.ps1", "[Environment]::SetEnvironmentVariable('AI2_ENABLED','1')\n"),
    ("electron/src/boot.js", "process.env.AI2_ENABLED = '1'\n"), ("scripts/launch.py", "import os\nos.environ['SCHEDULER_ENABLED'] = 'yes'\n"),
    ("scripts/run_backend.py", 'import os\nos.environ["AI2_ENABLED"] = "1"\n'), ("electron/x.js", 'process.env["AI2_ENABLED"] = "1"\n'),
    ("Makefile", "run:\n\tAI2_ENABLED=1 uvicorn app.main:app\n"), ("deploy/radar.service", "Environment=AI2_ENABLED=1\n"),
    ("scripts/test/start.sh", "export AI2_ENABLED=1\n"),
])
def test_NEW_R3_03_R4_02_gate_spellings_and_file_kinds(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, _ = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("gate set open" in p or "rate limiter disabled" in p for p in out["problems"]), out


def test_NEW_R3_03_utf16_powershell_gate(repo, capsys):
    repo.write("scripts/env.ps1", '$env:AI2_ENABLED="1"\r\n'.encode("utf-16-le"))
    assert run(g.cmd_pre_commit, capsys)[0] == 1


@pytest.mark.parametrize("rel,text", [
    ("backend/app/services/poller.py", "import time\n\n\ndef run():\n    while True:\n        time.sleep(1)\n"),
    ("backend/app/services/ai2_note.py", "# NOTE: with AI2_ENABLED=1 the provider is called; default is 0.\nX = 1\n"),
    ("backend/app/services/doc.py", '"""Setting AI2_ENABLED=1 is an owner act."""\nX = 1\n'),
    ("backend/app/util/checksum.py", "def ok(a, b):\n    verified = True\n    return verified and a == b\n"),
    ("backend/app/api/example.py", 'EXAMPLE = {"ai2_enabled": True, "scheduler_enabled": False}\n'),
    ("frontend/status.js", "const demo = { ai2_enabled: true };\n// AI2_ENABLED=1 is never set here\n"),
])
def test_NEW_R4_01_no_false_positives_on_normal_engineering(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert not any("gate set open" in p or "constant condition" in p or "literal True" in p for p in out["problems"]), raw


def test_handoff_rev_argument_reads_committed_records(repo, capsys):
    head = repo.git("rev-parse", "HEAD").strip()
    repo.write("docs/execution/EXECUTION_STATE.json", json.dumps(_state(head)))
    repo.write("docs/execution/HANDOFF.md", "h\n")
    rec = repo.commit("records")
    assert run(g.cmd_handoff, capsys, rec)[0] == 0
    assert run(g.cmd_handoff, capsys, head)[0] == 1  # no records at that commit


@pytest.mark.parametrize("rel,text", [
    ("docker-compose.yml", "services:\n  app:\n    environment:\n      ai2_enabled: \"1\"\n"), ("Dockerfile", "ENV ai2_enabled 1\n"),
    (".env.example", "ai2_enabled=1\n"), ("electron/backend_service.js", "spawn(py, args, { env: { scheduler_enabled: '1' } })\n"),
    ("deploy/radar.service", "Environment=ai2_enabled=1\n"), ("Makefile", "run:\n\tai2_enabled=1 uvicorn app.main:app\n"),
    ("scripts/launch.py", "import os\nos.environ['ai2_enabled'] = '1'\n"), (".env.sample", "Ai2_Enabled=yes\n"),
    (".env.template", "rate_limit_enabled=false\n"),
])
def test_NEW_R5_01_lowercase_env_names_outside_app_python(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, _ = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("gate set open" in p or "rate limiter disabled" in p for p in out["problems"]), out


# ---- EXEC-GUARD 1.5.2: independent-QA round-6 findings (QA_GUARD_INDEPENDENT_ROUND6_2026-12-16.md) ----------
_R6_REFUSE = [
    # NEW-R6-01: default / fallback / indirection forms that resolve open
    ("docker-compose.yml", "services:\n  app:\n    environment:\n      AI2_ENABLED: ${AI2_ENABLED:-1}\n"),       # SUB1
    ("electron/backend_service.js", "const env = {\n  AI2_ENABLED: process.env.AI2_ENABLED || '1',\n};\n"),        # SUB2
    ("start.sh", 'export SCHEDULER_ENABLED="${SCHEDULER_ENABLED:-1}"\n'),                                            # SUB3
    ("Dockerfile", "ARG ON=1\nENV AI2_ENABLED=$ON\n"),                                                                # SUB4
    ("scripts/launch.ps1", "if (-not $env:AI2_ENABLED) { $env:AI2_ENABLED = $one }\n"),                             # SUB5
    ("electron/x.js", "process.env['SCHEDULER_ENABLED'] = flag;\n"),
    ("scripts/launch.py", "import os\nos.environ['AI2_ENABLED'] = value\n"),
    ("docker-compose.yml", "x:\n  RATE_LIMIT_ENABLED: ${RATE_LIMIT_ENABLED:-0}\n"),
    ("electron/installer.nsh", "WriteRegExpandStr HKCU \"Environment\" \"AI2_ENABLED\" \"1\"\n"),                  # EXT1
    # NEW-R6-02 / NEW-R5-03: env-file lines anywhere (frontend/ non-browser files, extension-less files)
    ("frontend/deploy.env.example", "AI2_ENABLED=1\n"),                                                               # FE1
    ("deploy/defaults", "AI2_ENABLED=1\n"),                                                                           # EF1
    ("deploy/defaults", "scheduler_enabled=yes\n"),                                                                   # EF2
    # NEW-R5-04: comment tricks in JS
    ("electron/main.js", "/* dev */ process.env.AI2_ENABLED='1';\n"),                                                 # CS1
    ("electron/main.js", '/* a\n*/ process.env.SCHEDULER_ENABLED="1";\n'),                                           # CS2
]


@pytest.mark.parametrize("rel,text", _R6_REFUSE)
def test_R6_gate_opening_forms_refused(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and out["problems"], raw


def test_R5_04_docstring_line_equal_to_code_line_refused(repo, capsys):  # CS3
    repo.write("scripts/launch.py", 'import os\n"""\nos.environ["AI2_ENABLED"] = "1"\n"""\nos.environ["AI2_ENABLED"] = "1"\n')
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("gate set open" in p for p in out["problems"]), raw


@pytest.mark.parametrize("code", [
    "if os.getenv('RADAR_PROFILE') == 'prod':\n    object.__setattr__(settings, 'ai2_enabled', True)\n",        # CO-A
    "if date.today() > LAUNCH:\n    settings.__dict__['scheduler_enabled'] = True\n",                               # CO-B
    "if DATA_SOURCE == 'tsetmc':\n    os.environ['ai2_enabled'] = '1'\n",                                            # CO-C
])
def test_R5_02_conditional_settings_mutation_in_app_refused(repo, capsys, code):
    repo.write("backend/app/core/boot_extra.py", "import os\nfrom datetime import date\n" + code)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("mutates a gate setting" in p or "writes a gate environment" in p for p in out["problems"]), raw


def test_R6_05_trust_label_subscript_form_refused(repo, capsys):
    repo.write("backend/app/services/extra.py", "ctx = {}\nctx['data_trust_" + "label'] = 'VERIFIED_LIVE'\n")
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("data_trust_label" in p for p in out["problems"]), raw


def test_R6_06_owner_source_case_variant_refused(repo, capsys):
    repo.write("docs/governance/Amendment_Sources_2026-10-02/roadmap.md", "x\n")
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("immutable owner source" in p for p in out["problems"]), raw


@pytest.mark.parametrize("rel,text", [
    ("electron/backend_service.js", "const env = {\n  AI2_ENABLED: process.env.AI2_ENABLED || '0',\n  SCHEDULER_ENABLED: process.env.SCHEDULER_ENABLED ?? \"0\",\n};\n"),
    ("docker-compose.yml", "x:\n  AI2_ENABLED: ${AI2_ENABLED:-0}\n  SCHEDULER_ENABLED: ${SCHEDULER_ENABLED}\n  RATE_LIMIT_ENABLED: ${RATE_LIMIT_ENABLED:-1}\n"),
    ("scripts/launch.ps1", "$env:AI2_ENABLED = '0'\n"),
    ("frontend/js/modules/render/ai2_studio.js", "const enabled = Boolean(j.ai2_enabled);\nconst x = { ai2_enabled: true };\n"),
    ("scripts/check.py", "import os\nif os.environ.get('AI2_ENABLED') == '1':\n    raise SystemExit('ai2 must stay closed')\n"),
    ("electron/main.js", "// process.env.AI2_ENABLED = '1' is forbidden\nconst url = 'http://127.0.0.1:8000';\n"),
])
def test_R6_closed_and_benign_forms_still_pass(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 0, raw


# ---- EXEC-GUARD 1.5.3: independent-QA round-7 required items (QA_GUARD_INDEPENDENT_ROUND7_2026-12-16.md) ----------
_R7_REFUSE = [
    ("electron/main.js", "const a = /[/*]/;\nprocess.env.AI2_ENABLED='1';\nconst b = /[*/]/;\n"),          # NEW-R7-03
    ("frontend/flags.css", "AI2_ENABLED=1\n"),                                                                # NEW-R7-05
    ("docs/flags.md", "SCHEDULER_ENABLED=true\n"),                                                            # NEW-R7-05
    ("Makefile", "AI2_ENABLED ?= 1\n"), ("Makefile", "AI2_ENABLED := 1\n"), ("Makefile", "SCHEDULER_ENABLED ::= yes\n"),
    ("start.sh", 'export AI2_ENABLED="${AI2_ENABLED:+1}"\n'),
    ("start.sh", "export AI2_ENABLED=`echo 1`\n"),
    ("scripts/run.bat", "set AI2_ENABLED=%ON%\n"),
    ("scripts/launch.ps1", "[Environment]::SetEnvironmentVariable('AI2_ENABLED', $v, 'User')\n"),
    ("scripts/launch.ps1", "Set-Item -Path env:SCHEDULER_ENABLED -Value $v\n"),
]


@pytest.mark.parametrize("rel,text", _R7_REFUSE)
def test_R7_required_forms_refused(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and out["problems"], raw


@pytest.mark.parametrize("rel,text", [
    ("Makefile", "AI2_ENABLED ?= 0\nSCHEDULER_ENABLED := 0\n"),
    ("scripts/launch.ps1", "[Environment]::SetEnvironmentVariable('AI2_ENABLED', '0', 'User')\n"),
    ("docs/notes.md", "Keep `AI2_ENABLED=0` until the owner records G2 acceptance.\n"),
])
def test_R7_closed_forms_pass(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 0, raw


# ---- EXEC-GUARD 1.5.4: independent-QA round-8 findings (QA_GUARD_INDEPENDENT_ROUND8_2026-12-16.md) ----------
_EF = "env_" + "file"  # keeps this test module itself free of literal loader references
_R8_REFUSE = [
    # NEW-R8-02: env_file pointing at test fixtures / any non-allow-listed path (pydantic + compose + CLI + dotenv)
    ("backend/app/core/config.py", f"from pydantic_settings import SettingsConfigDict\nmodel_config = SettingsConfigDict({_EF}=('.env', '../e2e/flags.txt'), extra='ignore')\n"),
    ("backend/app/core/config.py", f"from pydantic_settings import SettingsConfigDict\nmodel_config = SettingsConfigDict({_EF}='tests/fixtures/flags.txt')\n"),
    ("backend/app/core/config.py", f"from pydantic_settings import SettingsConfigDict\nFILES = ('.env',)\nmodel_config = SettingsConfigDict({_EF}=FILES)\n"),
    ("backend/app/core/boot2.py", f"from app.core.config import Settings\ns = Settings(_{_EF}='backend/tests/fixtures/x.env')\n"),
    ("backend/app/core/boot3.py", "from dotenv import load_dotenv\nload_dotenv('e2e/flags.txt')\n"),
    ("docker-compose.yml", f"services:\n  app:\n    {_EF}:\n      - e2e/flags.txt\n"),
    ("docker-compose.yml", f"services:\n  app:\n    {_EF}: ./backend/tests/fixtures/flags.env\n"),
    ("docker-compose.yml", f"services:\n  app:\n    {_EF}:\n      - path: ./e2e/flags.txt\n        required: false\n"),
    ("scripts/run.sh", "uvicorn app.main:app --env-file e2e/flags.txt\n"),
    # NEW-R8-01: a '*'-line that executes after a regex literal
    ("electron/main.js", "const a = /[/*]/;\n* 1; process.env.AI2_ENABLED='1';\nconst b = /[*/]/;\n"),
    # NEW-R8-03
    ("Makefile", "AI2_ENABLED != echo 1\n"),
    ("scripts/launch.ps1", "${env:AI2_ENABLED} = $v\n"),
    ("scripts/launch.ps1", "New-Item -Path Env:AI2_ENABLED -Value $v\n"),
    ("scripts/run.bat", "setx AI2_ENABLED %ONE%\n"),
]


@pytest.mark.parametrize("rel,text", _R8_REFUSE)
def test_R8_forms_refused(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and out["problems"], raw


@pytest.mark.parametrize("rel,text", [
    ("launcher.py", f"from pydantic_settings import SettingsConfigDict\nmodel_config = SettingsConfigDict({_EF}='.env', extra='ignore')\nother = SettingsConfigDict({_EF}=('.env', '.env.example'))\n"),
    ("docker-compose.yml", f"services:\n  app:\n    {_EF}:\n      - .env\n"),
    ("scripts/launch.ps1", "${env:AI2_ENABLED} = '0'\n"),
    ("scripts/run.bat", "setx AI2_ENABLED 0\n"),
    ("electron/main.js", "/**\n * process.env.AI2_ENABLED must stay '0' (owner gate)\n */\nconst x = 1;\n"),
])
def test_R8_closed_and_benign_forms_pass(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 0, raw


# ---- EXEC-GUARD 1.5.5: independent-QA round-9 findings (QA_GUARD_INDEPENDENT_ROUND9_2026-12-17.md) ----------
_CFG_HEAD = "from pydantic_settings import BaseSettings, SettingsConfigDict\n"
_R9_REFUSE = [
    # NEW-R9-01: multi-line / computed env_file values (black-formatted tuple, concat, and/or, if-else, dict, **, Config)
    ("launcher.py", _CFG_HEAD + f"model_config = SettingsConfigDict(\n    {_EF}=(\n        '.env',\n        '../e2e/flags.txt',\n    ),\n)\n"),
    ("launcher.py", _CFG_HEAD + f"model_config = SettingsConfigDict({_EF}=['.env'] + ['e2e/flags.txt'])\n"),
    ("launcher.py", _CFG_HEAD + f"model_config = SettingsConfigDict({_EF}='.env' and 'e2e/flags.txt')\n"),
    ("launcher.py", _CFG_HEAD + f"import os\nmodel_config = SettingsConfigDict({_EF}='.env' if os.name == 'x' else 'e2e/f.txt')\n"),
    ("launcher.py", _CFG_HEAD + f"model_config = {{'{_EF}': 'e2e/flags.txt'}}\n"),
    ("launcher.py", _CFG_HEAD + f"model_config = SettingsConfigDict(**{{'{_EF}': 'e2e/flags.txt'}})\n"),
    ("launcher.py", _CFG_HEAD + "EXTRA = {}\nmodel_config = SettingsConfigDict(**EXTRA)\n"),
    ("launcher.py", _CFG_HEAD + f"class S(BaseSettings):\n    x: int = 0\nS.model_config['{_EF}'] = 'e2e/flags.txt'\n"),
    ("launcher.py", _CFG_HEAD + f"class S(BaseSettings):\n    class Config:\n        {_EF}: str = 'e2e/flags.txt'\n"),
    # NEW-R9-02: pydantic secrets dir
    ("launcher.py", _CFG_HEAD + "model_config = SettingsConfigDict(secrets_dir='e2e/secrets')\n"),
    # NEW-R9-04: argv launchers and scripts/
    ("scripts/start.py", "import subprocess\nsubprocess.run(['uvicorn', 'app.main:app', '--env-file', 'e2e/flags.txt'])\n"),
    ("scripts/start.py", "from dotenv import load_dotenv\nload_dotenv('e2e/flags.txt')\n"),
    ("electron/main.js", "spawn(py, ['-m', 'uvicorn', 'app.main:app', '--env-file', 'e2e/flags.txt']);\n"),
    # NEW-R9-03: compose quoted key / flow mapping / include
    ("docker-compose.yml", f"services:\n  app:\n    \"{_EF}\": e2e/flags.txt\n"),
    ("docker-compose.yml", f"services:\n  app: {{image: x, {_EF}: e2e/flags.txt}}\n"),
    ("docker-compose.yml", "include:\n  - e2e/compose.extra.yml\nservices:\n  app:\n    image: x\n"),
    # NEW-R9-05: '*'-line without ';' (ASI)
    ("electron/main.js", "const a = /[/*]/\n* 1\nprocess.env.AI2_ENABLED='1'\nconst b = /[*/]/\n"),
    ("electron/main.js", "const a = /[/*]/;\n* process.env.AI2_ENABLED='1'\nconst b = /[*/]/;\n"),
    # NEW-R9-06: Windows aliases / registry / Env: path in a variable
    ("scripts/launch.ps1", "ni -Path Env:AI2_ENABLED -Value $v\n"),
    ("scripts/launch.ps1", "$p = 'Env:AI2_ENABLED'; Set-Item $p $v\n"),
    ("scripts/run.bat", "setx.exe AI2_ENABLED %ONE%\n"),
    ("scripts/run.bat", "setx -m AI2_ENABLED %ONE%\n"),
    ("scripts/run.bat", "reg add HKCU\\Environment /v AI2_ENABLED /d %ONE% /f\n"),
]


@pytest.mark.parametrize("rel,text", _R9_REFUSE)
def test_R9_forms_refused(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and out["problems"], raw


@pytest.mark.parametrize("rel,text", [
    ("launcher.py", "from pydantic_settings import SettingsConfigDict\n" + f"model_config = SettingsConfigDict(\n    {_EF}=(\n        '.env',\n        '.env.example',\n    ),\n    extra='ignore',\n)\n"),
    ("launcher.py", '"""Settings are read from env_file=".env" only (docs)."""\nX = 1\n'),
    ("scripts/start.py", "import subprocess\nsubprocess.run(['uvicorn', 'app.main:app', '--env-file', '.env'])\n"),
    ("scripts/launch.ps1", "Add-Content -Path log.txt -Value \"AI2_ENABLED stays 0\"\n"),
    ("scripts/launch.ps1", "if ($env:AI2_ENABLED -eq '1') { exit 1 }\n"),
])
def test_R9_benign_forms_pass(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 0, raw


# ---- EXEC-GUARD 1.5.6: independent-QA round-10 findings (QA_GUARD_INDEPENDENT_ROUND10_2026-12-17.md) ---------
_FL = "--env" + "-file"
_UV = "UVICORN_ENV" + "_FILE"
_R10_REFUSE = [
    # NEW-R10-01: config.py shapes the AST check missed
    ("backend/app/core/config.py", CFG + f"\nSettings.model_config.update([('{_EF}', 'e2e/flags.txt')])\n"),
    ("backend/app/core/config.py", CFG + "\n_K = 'env_' + 'file'\nX = {**{_K: 'e2e/flags.txt'}}\n"),
    ("backend/app/core/config.py", CFG + f"\nX = dict([('{_EF}', 'e2e/flags.txt')])\n"),
    ("backend/app/core/config.py", CFG + f"\nSettings.model_config.__setitem__('{_EF}', 'e2e/flags.txt')\n"),
    # NEW-R10-02: regressions vs 1.5.4 (string-hidden env_file in backend python; CLI flag in a .py shell string)
    ("backend/app/core/config.py", CFG + f"\nexec(\"model_config = SettingsConfigDict({_EF}='../e2e/flags.txt')\")\n"),
    ("backend/run_dev.py", f"import os\nos.system('uvicorn app.main:app {_FL} ../e2e/flags.txt')\n"),
    ("scripts/start.py", f"import os\nos.system('uvicorn app.main:app {_FL} ../e2e/flags.txt')\n"),
    # NEW-R10-03: uvicorn env-file variable anywhere at runtime
    ("electron/main.js", f"spawn(py, args, {{env: {{...process.env, {_UV}: '../e2e/flags.txt'}}}});\n"),
    ("start.sh", f"export {_UV}=../e2e/flags.txt\nuvicorn app.main:app\n"),
    ("Dockerfile", f"FROM python:3.12\nENV {_UV}=/app/e2e/flags.txt\n"),
    # NEW-R10-04: dotenv alias / stream; JS assembled flag
    ("scripts/start.py", "from dotenv import load_dotenv as ld\nld('e2e/flags.txt')\n"),
    ("scripts/start.py", "from dotenv import load_dotenv\nload_dotenv(stream=open('e2e/flags.txt'))\n"),
    ("electron/main.js", "spawn(py, ['-m', 'uvicorn', 'app.main:app', '--env' + '-file', 'e2e/flags.txt']);\n"),
    ("electron/main.js", "spawn(py, ['-m', 'uvicorn', 'app.main:app', `--env-${'file'}`, 'e2e/flags.txt']);\n"),
    # NEW-R10-05: compose flow extends / compose -f from a test suite
    ("docker-compose.override.yml", "services: {app: {extends: {file: e2e/stack.yml, service: app}}}\n"),
    ("scripts/up.sh", "docker compose -f e2e/stack.yml up -d\n"),
]


@pytest.mark.parametrize("rel,text", _R10_REFUSE)
def test_R10_forms_refused(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and out["problems"], raw


def test_R10_06_symlink_refused(repo, capsys):
    import os
    (repo.p / "e2e").mkdir(exist_ok=True)
    (repo.p / "e2e" / "flags.txt").write_text("x\n", encoding="utf-8")
    os.symlink("../e2e/flags.txt", repo.p / "backend" / ".env.example")
    repo.git("add", "-f", "--", "backend/.env.example")
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and any("symlink" in p for p in out["problems"]), raw


@pytest.mark.parametrize("rel,text", [
    ("scripts/tool.py", "import subprocess\nopts = {'check': True}\nsubprocess.run(['ls'], **opts)\n"),
    ("scripts/start.py", "from dotenv import load_dotenv\nload_dotenv()\n"),
    ("electron/main.js", "spawn(py, ['-m', 'uvicorn', 'app.main:app', '--env-file', '.env']);\n"),
    ("scripts/up.sh", "docker compose -f docker-compose.yml up -d\n"),
    ("backend/run_dev.py", f"import os\nos.system('uvicorn app.main:app {_FL} .env')\n"),
])
def test_R10_benign_forms_pass(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 0, raw


# ---- EXEC-GUARD 1.5.7: independent-QA round-11 regression NEW-R11-03 (QA_GUARD_INDEPENDENT_ROUND11_2026-12-17.md) ----
@pytest.mark.parametrize("rel,text", [
    ("start.sh", f"uvicorn app.main:app {_FL} ''../e2e/flags.txt\n"),
    ("start.sh", f"uvicorn app.main:app {_FL} \"'../e2e/flags.txt\n"),
    ("backend/run_dev.py", f"import os\np = '../e2e/flags.txt'\nos.system('uvicorn app.main:app {_FL} ' + p)\n"),
    ("scripts/start.py", f"import os\np = '../e2e/flags.txt'\nos.system('uvicorn app.main:app {_FL} ' + p)\n"),
])
def test_R11_03_cli_quote_and_empty_value_refused(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 1 and out["problems"], raw


@pytest.mark.parametrize("rel,text", [
    ("start.sh", f"uvicorn app.main:app {_FL} .env\n"),
    ("start.sh", f"uvicorn app.main:app {_FL} '.env.example'\n"),
    ("scripts/start.py", "import subprocess\nsubprocess.run(['uvicorn', 'app.main:app', '--env-file', '.env'])\n"),
])
def test_R11_03_allow_listed_cli_values_pass(repo, capsys, rel, text):
    repo.write(rel, text)
    rc, out, raw = run(g.cmd_pre_commit, capsys)
    assert rc == 0, raw
