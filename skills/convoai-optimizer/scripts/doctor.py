"""Offline installation check. This never sends business data or uses credentials."""

from pathlib import Path
import shutil
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import optimizer
import authoring
import plan
import importlib

for module in (
    "reframe_checks",
    "reapo",
    "editor",
    "bridge",
    "validate_handoff",
    "quick_test",
    "rewrite",
    "suite",
):
    importlib.import_module(module)

for scene, count in [("sales", 8), ("general", 7)]:
    name, path = authoring.select(dict(scene=scene, conversion_evidence="demo"))
    titles = optimizer.headings(path.read_text())
    if len(titles) != (count + (name == "general")):
        raise ValueError("Template error: " + name)
for skill in (plan.FIRST, plan.LOOP, plan.FRAME, "convoai-optimizer"):
    if not (root / skill / "SKILL.md").is_file():
        raise FileNotFoundError(skill)
print("OK: four skills, 销售模版 + 通用模版, embedded ReAPO imports")
print(
    "Default: host. Optional Codex CLI:",
    "found (login not checked)"
    if shutil.which("codex")
    else "not installed (optional)",
)
