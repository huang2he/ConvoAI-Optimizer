"""Prepare a local, CPU-only embedding runtime in an isolated Python environment."""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from research_project import load_project, lock
from transcript_analysis import _project_path

MODEL = "BAAI/bge-small-zh-v1.5"
REVISION = "7999e1d3359715c523056ef9478215996d62a620"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project", required=True)
    p.add_argument("--scope", required=True)
    p.add_argument("--model-path", type=Path)
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    root, _ = load_project(args)
    if args.offline or args.model_path:
        os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    from huggingface_hub import snapshot_download
    from sentence_transformers import SentenceTransformer
    import importlib

    for module in ("bertopic", "umap", "hdbscan"):
        importlib.import_module(module)

    path = args.model_path or Path(
        snapshot_download(
            MODEL,
            revision=REVISION,
            local_files_only=args.offline,
            token=False,
            allow_patterns=[
                "*.json",
                "model.safetensors",
                "*.txt",
                "1_Pooling/*",
                "2_Normalize/*",
            ],
        )
    )
    model = SentenceTransformer(
        str(path.resolve()),
        device="cpu",
        local_files_only=True,
        trust_remote_code=False,
        model_kwargs={"use_safetensors": True},
    )
    if model.encode(["测试通话"], show_progress_bar=False).shape != (1, 512):
        raise RuntimeError("Unexpected embedding shape")
    with lock(root):
        dest = _project_path(root, "config/runtime.json")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("x", encoding="utf-8") as f:
            json.dump(
                dict(
                    interpreter=sys.executable,
                    model_path=str(path.resolve()),
                    status="ready",
                ),
                f,
            )
    print("Local model and clustering dependencies ready")


if __name__ == "__main__":
    main()
