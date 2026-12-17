"""Scoped workspace for portable recording research."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import uuid


def load_project(args):
    root = Path(args.project).expanduser().resolve()
    meta = root / "project.json"
    if meta.is_symlink():
        raise ValueError("Invalid project path")
    identity = json.loads(meta.read_bytes())
    if not args.scope.strip() or identity.get("scope") != args.scope:
        raise ValueError("Check project scope")
    return root, identity


@contextmanager
def lock(root):
    marker = root / ".research-lock"
    marker.mkdir()
    try:
        yield
    finally:
        marker.rmdir()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init"])
    parser.add_argument("--project", required=True)
    parser.add_argument("--scope", required=True)
    args = parser.parse_args()
    root = Path(args.project).expanduser().resolve()
    if not args.scope.strip():
        parser.error("Set a non-empty scope")
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        parser.error("Choose an empty project directory")
    with (root / "project.json").open("x", encoding="utf-8") as f:
        json.dump(
            {"scope": args.scope, "project_id": uuid.uuid4().hex}, f, ensure_ascii=False
        )
