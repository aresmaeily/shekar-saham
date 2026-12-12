"""EXEC-2026-12-11 — the lifecycle guard behind .githooks/ (fail-closed checks)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("exec_guard", ROOT / "scripts" / "exec_guard.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)  # type: ignore[union-attr]


def test_protected_paths_refused():
    bad = ["data/shekar.db", "data/backups/x.db", ".env", "certs/site.pem", "data/market_cache.json",
           "docs/governance/amendment_sources_2026-10-02/02_EXECUTION_ROADMAP_CURRENT_2026-10-02.md"]
    for p in bad:
        assert g.check_paths([p]), p
    assert g.check_paths([".env.example", "backend/app/main.py", "docs/execution/HANDOFF.md"]) == []


def test_secret_rules_detect_without_echoing_value():
    fake = "ghp_" + "A" * 36
    hits = g.scan_text_for_secrets("x.py", f"token = '{fake}'")
    assert hits and fake not in hits[0]
    assert g.scan_text_for_secrets("x.py", "AI2_ENABLED=0  # no secret here") == []


def test_committed_gate_defaults_are_closed():
    assert g.check_gates() == []


def test_pre_push_refuses_main_pr2_deletion(capsys):
    z = "0" * 40
    head = g._git("rev-parse", "HEAD").strip()
    assert g.cmd_pre_push(f"refs/heads/x {head} refs/heads/main {z}\n") == 1
    assert g.cmd_pre_push(f"refs/heads/x {head} refs/heads/release/web-rc1 {z}\n") == 1
    assert g.cmd_pre_push(f"(delete) {z} refs/heads/feature {head}\n") == 1
    assert g.cmd_pre_push(f"refs/heads/x {head} refs/heads/exec/new-branch {z}\n") == 0
    capsys.readouterr()


def test_state_validator_vocabulary_and_termination_guard():
    good = {"repository": "r", "branch": "b", "base_sha": "a", "head_sha": "b", "resume_point": "x",
            "policy_version": "p", "tasks": [
                {"id": "T1", "status": "TESTED", "owner_agent": "A5", "next_action": "CI on exact SHA"},
                {"id": "T2", "status": "OWNER_GATED", "owner_agent": "A1", "next_action": "owner act", "blocker": "Two-Key"}]}
    assert g.validate_state(good) == []
    bad = json.loads(json.dumps(good))
    bad["tasks"][0]["status"] = "DONE-ISH"
    bad["tasks"][1].pop("blocker")
    bad["tasks"].append({"id": "T3", "status": "NOT_STARTED", "owner_agent": "A5", "next_action": "do it"})
    bad["declared_complete"] = True
    probs = "\n".join(g.validate_state(bad))
    assert "not in the allowed vocabulary" in probs
    assert "without an exact blocker" in probs
    assert "declared_complete while unblocked tasks remain" in probs


def test_repository_execution_state_passes_handoff_guard(capsys):
    assert g.cmd_handoff() == 0, capsys.readouterr().out


def test_pre_commit_is_binary_safe_and_refuses_data_store(tmp_path, monkeypatch, capsys):
    """Executed-hook finding 2026-12-11: a staged binary DB crashed the guard with
    UnicodeDecodeError instead of a reasoned refusal. The guard must refuse by rule."""
    import subprocess as sp
    repo = tmp_path / "r"
    (repo / "data").mkdir(parents=True)
    (repo / "backend" / "app" / "core").mkdir(parents=True)
    cfg = (ROOT / "backend" / "app" / "core" / "config.py").read_text(encoding="utf-8")
    (repo / "backend" / "app" / "core" / "config.py").write_text(cfg, encoding="utf-8")
    (repo / "data" / "x.db").write_bytes(bytes(range(256)) * 4)
    sp.run(["git", "init", "-q"], cwd=repo, check=True)
    sp.run(["git", "add", "-f", "data/x.db"], cwd=repo, check=True)
    monkeypatch.setattr(g, "ROOT", repo)
    assert g.cmd_pre_commit() == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "REFUSED"
    assert any("protected path staged: data/x.db" in p for p in out["problems"])


def _scratch_repo(tmp_path, monkeypatch):
    import subprocess as sp
    repo = tmp_path / "s"
    (repo / "backend" / "app" / "core").mkdir(parents=True)
    cfg = (ROOT / "backend" / "app" / "core" / "config.py").read_text(encoding="utf-8")
    (repo / "backend" / "app" / "core" / "config.py").write_text(cfg, encoding="utf-8")
    run = lambda *a: sp.run(list(a), cwd=repo, check=True, capture_output=True)  # noqa: E731
    run("git", "init", "-q")
    run("git", "add", "-A")
    run("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base")
    monkeypatch.setattr(g, "ROOT", repo)
    return repo, run, cfg


def test_G1_pre_commit_judges_staged_gate_not_worktree(tmp_path, monkeypatch, capsys):
    repo, run, cfg = _scratch_repo(tmp_path, monkeypatch)
    f = repo / "backend" / "app" / "core" / "config.py"
    f.write_text(cfg.replace('_env_bool("AI2_ENABLED", "0")', '_env_bool("AI2_ENABLED", "1")'), encoding="utf-8")
    run("git", "add", "-A")
    f.write_text(cfg, encoding="utf-8")  # worktree restored, index still open
    assert g.cmd_pre_commit() == 1
    assert "gate default not closed" in capsys.readouterr().out


def test_G2_pre_push_judges_pushed_commit_not_worktree(tmp_path, monkeypatch, capsys):
    repo, run, cfg = _scratch_repo(tmp_path, monkeypatch)
    f = repo / "backend" / "app" / "core" / "config.py"
    f.write_text(cfg.replace('_env_bool("SCHEDULER_ENABLED", "0")', '_env_bool("SCHEDULER_ENABLED", "1")'), encoding="utf-8")
    run("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-am", "open")
    sha = g._git("rev-parse", "HEAD").strip()
    run("git", "checkout", "-q", "HEAD~1", "--", "backend/app/core/config.py")
    z = "0" * 40
    assert g.cmd_pre_push(f"refs/heads/f {sha} refs/heads/feature {z}\n") == 1
    assert "gate default not closed" in capsys.readouterr().out


def test_G4_only_added_lines_are_scanned_for_secrets(tmp_path, monkeypatch, capsys):
    repo, run, _ = _scratch_repo(tmp_path, monkeypatch)
    fixture = repo / "fixture.py"
    fixture.write_text("FAKE = 'sk-" + "a" * 40 + "'\n", encoding="utf-8")
    run("git", "add", "-A")
    run("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "fixture", "--no-verify")
    fixture.write_text(fixture.read_text() + "# harmless comment\n", encoding="utf-8")
    run("git", "add", "-A")
    assert g.cmd_pre_commit() == 0, capsys.readouterr().out
    fixture.write_text(fixture.read_text() + "NEW = 'AKIA" + "B" * 16 + "'\n", encoding="utf-8")
    run("git", "add", "-A")
    assert g.cmd_pre_commit() == 1
    capsys.readouterr()


def test_G5_G7_env_templates_allowed_and_more_key_formats_detected():
    for ok in (".env.example", ".env.sample", ".env.template"):
        assert g.check_paths([ok]) == [], ok
    assert g.check_paths([".env.local"])
    d = "-" * 5  # built at runtime so this test file is not itself flagged by the guard
    for text in (d + "BEGIN ENCRYPTED PRIVATE KEY" + d, d + "BEGIN PGP PRIVATE KEY BLOCK" + d, "k='AIza" + "x" * 35 + "'"):
        assert g.scan_text_for_secrets("f", text), text
