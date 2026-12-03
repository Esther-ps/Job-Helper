"""Comprobaciones de documentación de proyecto (constitución, AGENTS, compliance)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETUP_CONSTITUTION = (
    ROOT / ".agents/skills/setup-constitution/scripts/setup-constitution.mjs"
)
SETUP_COMPLIANCE = (
    ROOT / ".agents/skills/setup-compliance/scripts/setup-compliance.mjs"
)
AGENTS_MD = ROOT / "AGENTS.md"


def _run_node_detect(script: Path) -> dict:
    proc = subprocess.run(
        ["node", str(script), "detect"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(proc.stdout)


def test_setup_constitution_detect() -> None:
    data = _run_node_detect(SETUP_CONSTITUTION)
    files = data["files"]
    assert files["constitution"]["state"] == "existe"
    assert files["agents"]["state"] == "existe"
    assert files["constitution"]["personalData"] is False


def test_setup_compliance_detect_four_docs() -> None:
    data = _run_node_detect(SETUP_COMPLIANCE)
    docs = data["docs"]
    for key in ("ai-act", "dpia", "security", "system-card"):
        assert docs[key] != "ausente"


def test_agents_md_relative_links_resolve() -> None:
    text = AGENTS_MD.read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)]+)\)", text)
    for href in links:
        if href.startswith("http://") or href.startswith("https://"):
            continue
        if href.startswith("#"):
            continue
        target = (ROOT / href).resolve()
        assert target.exists(), f"Broken link in AGENTS.md: {href}"