"""Install five sibling skills without overwriting existing skills."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parent
names = (
    "convoai-optimizer",
    "the-first-prompt",
    "optimizer-loop-runner",
    "reframe-after-rounds",
    "voice-recording-research",
)
target = Path(os.environ.get("CONVOAI_SKILLS_DIR", Path.home() / ".agents" / "skills"))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--target", type=Path, default=target)
args = parser.parse_args()
target = args.target.expanduser().resolve()
if not shutil.which("uv"):
    sys.exit(
        "Install uv first: https://docs.astral.sh/uv/getting-started/installation/"
    )
for name in names:
    dst = target / name
    if dst.exists() or dst.is_symlink():
        sys.exit(
            f"Refusing to overwrite {dst}. Use --target with a fresh skills directory."
        )
created = []
try:
    target.mkdir(parents=True, exist_ok=True)
    for name in names:
        dst = target / name
        dst.mkdir()
        created.append(dst)
        shutil.copytree(
            root / "skills" / name,
            dst,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns(".venv", "__pycache__", "*.pyc", ".DS_Store"),
        )
    m = target / names[0]
    subprocess.run(
        ["uv", "sync", "--frozen", "--no-dev", "--python", "3.12"],
        cwd=m,
        check=True,
        env={
            k: v
            for k, v in os.environ.items()
            if k not in ("UV_PROJECT_ENVIRONMENT", "VIRTUAL_ENV")
        },
    )
    py = m / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run([str(py), "-I", str(m / "scripts/doctor.py")], check=True)
except BaseException:
    for dst in reversed(created):
        shutil.rmtree(dst, ignore_errors=True)
    raise
print("Installed in", target)
