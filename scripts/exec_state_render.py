#!/usr/bin/env python3
"""Render docs/execution/TASK_REGISTRY.md from EXECUTION_STATE.json (single source of truth).
Deterministic; run after every state change. Stdlib only."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "docs" / "execution"


def main() -> int:
    st = json.loads((EX / "EXECUTION_STATE.json").read_text(encoding="utf-8"))
    lines = [
        "# TASK REGISTRY — generated from EXECUTION_STATE.json (do not edit by hand)",
        "",
        f"Repository `{st['repository']}` · branch `{st['branch']}` · base `{st['base_sha']}` · policy `{st['policy_version']}`",
        "",
        "Status vocabulary: NOT_STARTED · IN_PROGRESS · IMPLEMENTED · TESTED · INTEGRATION_VERIFIED · RUNTIME_VERIFIED · OPERATIONALLY_VERIFIED · OWNER_GATED · BLOCKED · REJECTED. No completion percentage is computed (OA-8).",
        "",
        "Acceptance levels are kept separate: implementation · local test · independent QA · exact-SHA CI · operational · owner approval.",
        "",
        "| ID | Phase | Requirement | Responsible | Validation | Status | Code commit | Test command | Result | Evidence | Blocker | Next action |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for t in st["tasks"]:
        cells = [t["id"], t.get("phase", ""), t.get("requirement", ""), t["owner_agent"], t.get("validation", t.get("reviewer", "")),
                 f"**{t['status']}**", t.get("code_commit", ""), t.get("test_command", ""), t.get("test_result", ""),
                 t.get("evidence", ""), t.get("blocker", ""), t.get("next_action", "")]
        lines.append("| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in cells) + " |")
    (EX / "TASK_REGISTRY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"rendered {len(st['tasks'])} tasks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
