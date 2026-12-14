"""EXEC lifecycle guard (scripts/exec_guard.py, EXEC-GUARD-1.2.0) — adversarial tests.

Each case runs the guard against a real scratch git repository carrying the real
backend/app/core/config.py. Covers the 2026-12-11 findings G1-G7 and the
2026-12-14 independent-QA findings NEW-01..NEW-12 (that report rejected 1.1.0).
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
    def __init__(self, path: Path, monkeypatch):
        self.p = path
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
    return run(g.cmd_pre_push, capsys, line + "\n")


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


def test_deletion_and_malformed_lines_refused(repo, capsys):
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
            "policy_version": "p", "gates": dict(g.CLOSED_GATES),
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
