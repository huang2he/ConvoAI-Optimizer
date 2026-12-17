#!/usr/bin/env python3
"""Raw transcript -> local BGE/BERTopic -> evidence-backed post-cluster review.

Normalization and provenance are mechanical. This module never generates or
requires intent/emotion/agent-issue summaries, and makes no LLM/API calls.
"""

import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import research_project as project

ROLES = {"销售": "assistant", "客户": "user", "系统": "system", "未知": "unknown"}
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}\Z")


def json_bytes(value):
    return (
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    ).encode("utf-8")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _json_copy(value):
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))
    except (ValueError, TypeError, OverflowError, RecursionError) as exc:
        raise ValueError("Expected finite JSON data") from exc


def normalize_conversations(value):
    """Preserve full input order and records; never manufacture tool invocations."""
    value = _json_copy(value)
    entries = value.get("conversations") if isinstance(value, dict) else value
    if not isinstance(entries, list) or not entries:
        raise ValueError("Expected a nonempty conversations list")
    result, conversation_ids, message_ids = [], set(), set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Conversation must be an object")
        cid = entry.get("conversation_id", entry.get("call_id"))
        if not _text(cid) or cid in conversation_ids:
            raise ValueError("Conversation IDs must be nonempty stable unique strings")
        conversation_ids.add(cid)
        turns = entry.get("messages", entry.get("turns"))
        if not isinstance(turns, list) or not turns:
            raise ValueError(
                "Full conversation messages must be a nonempty ordered list"
            )
        messages = []
        for index, turn in enumerate(turns, 1):
            if not isinstance(turn, dict):
                raise ValueError("Message must be an object")
            mid = turn.get("message_id", turn.get("sid", turn.get("segment_id")))
            generated = mid is None
            if generated:
                mid = f"{cid}:m{index:04d}"
            if not _text(mid) or mid in message_ids:
                raise ValueError("Message IDs must be nonempty globally unique strings")
            message_ids.add(mid)
            content = turn.get("content", turn.get("text"))
            if not isinstance(content, str):
                raise ValueError("Message content/text must be a raw string")
            original_role = turn.get("original_role", turn.get("role", "unknown"))
            if not isinstance(original_role, str):
                raise ValueError("Message role must be a string")
            raw_role = turn.get("role", "unknown")
            if not isinstance(raw_role, str):
                raise ValueError("Message role must be a string")
            role = ROLES.get(raw_role, raw_role)
            if role not in ("user", "assistant", "system", "tool", "unknown"):
                role = "unknown"
            source = turn.get("source", {})
            if not isinstance(source, dict):
                raise ValueError("Message source must be an object")
            message = {
                "message_id": mid,
                "role": role,
                "content": content,
                "original_role": original_role,
                "generated_id": turn.get("generated_id", generated),
                "source": source,
                "original_record": turn.get("original_record", turn),
            }
            for key in (
                "tool_calls",
                "tool_call_id",
                "tool_name",
                "result",
                "event",
                "timestamp",
            ):
                if key in turn:
                    message[key] = turn[key]
            messages.append(message)
        source = entry.get("source", {})
        if not isinstance(source, dict):
            raise ValueError("Conversation source must be an object")
        result.append(
            {
                "conversation_id": cid,
                "messages": messages,
                "source": source,
                "original_record": entry.get("original_record", entry),
            }
        )
    return {"schema_version": 1, "conversations": result}


def _sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _project_path(root, path):
    """Resolve project-contained paths; reject symlinked managed artifacts."""
    root, path = Path(root).resolve(), Path(path)
    if ".." in path.parts:
        raise ValueError("Parent path components are not allowed")
    if not path.is_absolute():
        path = root / path
    try:
        resolved = path.resolve()
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            "Managed analysis paths must remain inside the project"
        ) from exc
    current = path.absolute()
    while current.resolve() != root:
        if current.parent == current:
            raise ValueError("Invalid project root")
        if current.is_symlink():
            raise ValueError("Symlinks are not allowed for managed analysis paths")
        current = current.parent
    if current.is_symlink():
        raise ValueError("Symlinks are not allowed for managed analysis paths")
    return resolved


PROFILE = "direct-transcript-v1"

ROLE_LABELS = {"assistant": "销售", "user": "客户", "unknown": "未知"}


def write_json(path, value):
    path.write_bytes(json_bytes(value))


def write_jsonl(path, values):
    with path.open("w", encoding="utf-8") as stream:
        for value in values:
            stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + "\n")


def build_segments(conversations, context_chars=120):
    """Preserve literal utterances, source roles and order; don't infer labels."""
    if type(context_chars) is not int or context_chars < 0:
        raise ValueError("Invalid context_chars")
    data = normalize_conversations(conversations)
    result = []
    excluded = []
    for call in data["conversations"]:
        spoken = []
        for index, message in enumerate(call["messages"]):
            if message["role"] not in ROLE_LABELS or not message["content"].strip():
                excluded.append(
                    {
                        "conversation_id": call["conversation_id"],
                        "message_id": message["message_id"],
                        "role": message["role"],
                        "reason": "non-spoken role"
                        if message["role"] not in ROLE_LABELS
                        else "empty text",
                    }
                )
                continue
            spoken.append((index, message))
        for index, (original_index, message) in enumerate(spoken):
            previous = spoken[index - 1][1] if index else None
            following = spoken[index + 1][1] if index + 1 < len(spoken) else None
            role = message["role"]
            text = message["content"]
            encoding = "本轮" + ROLE_LABELS[role] + "：" + text
            if previous and context_chars:
                encoding += (
                    "\n上一轮"
                    + ROLE_LABELS[previous["role"]]
                    + "："
                    + previous["content"][-context_chars:]
                )
            item = {
                "sid": message["message_id"],
                "conversation_id": call["conversation_id"],
                "call_id": call["conversation_id"],
                "role": role,
                "source_role": message["original_role"],
                "text": text,
                "source": message["source"],
                "message_index": original_index,
                "previous_sid": previous["message_id"] if previous else None,
                "next_sid": following["message_id"] if following else None,
                "encoding_input": encoding,
            }
            if "timestamp" in message:
                item["timestamp"] = message["timestamp"]
            result.append(item)
    return data, result, excluded


def encoding_units(segments):
    units = []
    lookup = {}
    for segment in segments:
        key = (segment["role"], segment["encoding_input"])
        if key not in lookup:
            lookup[key] = len(units)
            units.append(
                {
                    "unit_id": f"E{len(units) + 1:06d}",
                    "role": segment["role"],
                    "text": segment["text"],
                    "encoding_input": segment["encoding_input"],
                    "segment_ids": [],
                }
            )
        units[lookup[key]]["segment_ids"].append(segment["sid"])
    return units


def cluster_transcripts(
    project_root,
    conversations,
    source_bytes,
    output_dir,
    *,
    run_id=None,
    min_cluster_size=20,
    min_samples=5,
    n_neighbors=15,
    batch_size=64,
    context_chars=120,
):
    root = Path(project_root).resolve()
    out = _project_path(root, output_dir)
    run_id = run_id or out.name
    if not isinstance(run_id, str) or not SLUG.fullmatch(run_id):
        raise ValueError("Unsafe run_id")
    if out.exists():
        raise ValueError("Run directory already exists; choose a new run_id")
    for name, value, minimum in [
        ("min_cluster_size", min_cluster_size, 2),
        ("min_samples", min_samples, 1),
        ("n_neighbors", n_neighbors, 2),
        ("batch_size", batch_size, 1),
    ]:
        if type(value) is not int or value < minimum:
            raise ValueError("Invalid " + name)
    if normalize_conversations(json.loads(source_bytes)) != normalize_conversations(
        conversations
    ):
        raise ValueError("Source archive differs from supplied conversations")
    normalized, segments, excluded = build_segments(conversations, context_chars)
    if not segments:
        raise ValueError("No nonempty source utterances to encode")
    units = encoding_units(segments)
    runtime_path = _project_path(root, "config/runtime.json")
    runtime = json.loads(runtime_path.read_text())
    configured = runtime.get("interpreter")
    if (
        configured
        and Path(configured).expanduser().absolute() != Path(sys.executable).absolute()
    ):
        raise ValueError("Use the interpreter recorded in config/runtime.json")
    model_value = runtime.get("model_path")
    if not isinstance(model_value, str) or not model_value:
        raise ValueError("Run bootstrap: missing local BGE model_path")
    model = Path(model_value).expanduser()
    model = model if model.is_absolute() else root / model
    if not model.is_dir():
        raise ValueError("Configured local model is missing")
    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false"
    )
    started = time.monotonic()
    import numpy as np
    from sentence_transformers import SentenceTransformer
    from bertopic import BERTopic
    from umap import UMAP
    from hdbscan import HDBSCAN
    from sklearn.feature_extraction.text import CountVectorizer

    encoder = SentenceTransformer(
        str(model),
        device="cpu",
        local_files_only=True,
        trust_remote_code=False,
        model_kwargs={"use_safetensors": True},
    )
    lengths = encoder.tokenizer(
        [u["encoding_input"] for u in units],
        truncation=False,
        padding=False,
        return_length=True,
    )["length"]
    limit = encoder.max_seq_length
    truncated = [u["unit_id"] for u, n in zip(units, lengths) if n > limit]
    t = time.monotonic()
    vectors = np.asarray(
        encoder.encode(
            [u["encoding_input"] for u in units],
            normalize_embeddings=True,
            batch_size=batch_size,
            show_progress_bar=False,
        ),
        dtype="float32",
    )
    if (
        vectors.ndim != 2
        or len(vectors) != len(units)
        or not np.isfinite(vectors).all()
    ):
        raise ValueError("Invalid BGE embedding matrix")
    encode_seconds = time.monotonic() - t
    out.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="." + run_id + "-", dir=out.parent))
    try:
        (stage / "source-conversations.json").write_bytes(source_bytes)
        write_json(stage / "conversations.json", normalized)
        write_json(stage / "runtime.json", runtime)
        write_jsonl(stage / "segments.jsonl", segments)
        write_json(stage / "excluded-messages.json", excluded)
        write_jsonl(stage / "embedding_index.jsonl", units)
        np.save(stage / "embeddings.npy", vectors, allow_pickle=False)
        manifest = {
            "schema_version": 1,
            "analysis_profile": PROFILE,
            "run_id": run_id,
            "status": "algorithm_complete_review_pending",
            "post_cluster_review_status": "pending",
            "wording_map_version": 3,
            "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "precluster_llm_summaries": False,
            "precluster_llm_calls": 0,
            "external_model_api_calls": 0,
            "conversations_sha256": hashlib.sha256(source_bytes).hexdigest(),
            "counts": {
                "conversations": len(normalized["conversations"]),
                "source_messages": sum(
                    len(c["messages"]) for c in normalized["conversations"]
                ),
                "spoken_segments": len(segments),
                "unique_encoding_inputs": len(units),
                "excluded_messages": len(excluded),
                "truncated_encoding_inputs": len(truncated),
            },
            "parameters": {
                "encoder": "BAAI/bge-small-zh-v1.5",
                "model_path": str(model),
                "batch_size": batch_size,
                "device": "cpu",
                "normalize_embeddings": True,
                "max_seq_length": limit,
                "context_chars": context_chars,
                "input": "current source utterance followed by previous source utterance; no summaries",
                "partitions": "source assistant/user/unknown roles, only groups actually present",
                "deduplication": "exact role+encoding_input; original occurrences retained",
                "truncation_policy": "model token limit logged; full source text kept for prioritized review",
            },
            "truncated_unit_ids": truncated,
            "runtime_sha256": _sha(runtime_path),
            "versions": {},
            "groups": [],
            "timings": {"bge_encoding_seconds": encode_seconds},
        }
        for package in [
            "numpy",
            "torch",
            "sentence-transformers",
            "bertopic",
            "umap-learn",
            "hdbscan",
            "scikit-learn",
        ]:
            try:
                manifest["versions"][package] = importlib.metadata.version(package)
            except importlib.metadata.PackageNotFoundError:
                manifest["versions"][package] = "unknown"
        all_labels = []
        tasks = []
        segment_byid = {s["sid"]: s for s in segments}
        t = time.monotonic()
        for role in ROLE_LABELS:
            indices = [i for i, u in enumerate(units) if u["role"] == role]
            if not indices:
                continue
            n = len(indices)
            directory = stage / role
            directory.mkdir()
            info = {
                "role": role,
                "label": ROLE_LABELS[role],
                "unique_inputs": n,
                "segments": sum(len(units[i]["segment_ids"]) for i in indices),
                "status": "insufficient_data",
                "clusters": 0,
                "noise_unique_inputs": 0,
                "noise_segments": 0,
            }
            labels = []
            topic = None
            if n >= 5:
                size = min(min_cluster_size, max(2, n // 2))
                up = {
                    "n_neighbors": min(n_neighbors, n - 1),
                    "n_components": min(5, n - 2),
                    "min_dist": 0.0,
                    "metric": "cosine",
                    "random_state": 42,
                    "init": "random",
                    "n_jobs": 1,
                }
                hp = {
                    "min_cluster_size": size,
                    "min_samples": min(min_samples, size),
                    "metric": "euclidean",
                    "cluster_selection_method": "eom",
                    "prediction_data": False,
                }
                # Explicit multilingual mode retains Chinese in BERTopic's preprocessing.
                topic = BERTopic(
                    language="multilingual",
                    embedding_model=None,
                    umap_model=UMAP(**up),
                    hdbscan_model=HDBSCAN(**hp),
                    vectorizer_model=CountVectorizer(
                        analyzer="char", ngram_range=(1, 2)
                    ),
                    calculate_probabilities=False,
                    verbose=False,
                )
                labels, _ = topic.fit_transform(
                    [units[i]["text"] for i in indices], embeddings=vectors[indices]
                )
                labels = [int(x) for x in labels]
                if len(labels) != n:
                    raise ValueError("Wrong number of cluster labels")
                info.update(
                    status="clustered",
                    clusters=len(set(labels) - {-1}),
                    noise_unique_inputs=labels.count(-1),
                    noise_segments=sum(
                        len(units[indices[j]]["segment_ids"])
                        for j, label in enumerate(labels)
                        if label == -1
                    ),
                    parameters={"umap": up, "hdbscan": hp},
                )
            rows = []
            representatives = []
            for j, i in enumerate(indices):
                label = labels[j] if labels else None
                key = (
                    f"{role}:{label}" if label is not None else f"{role}:not_clustered"
                )
                row = {
                    "unit_id": units[i]["unit_id"],
                    "role": role,
                    "cluster_id": label,
                    "cluster_key": key,
                    "segment_ids": units[i]["segment_ids"],
                }
                rows.append(row)
                all_labels.append(row)
            for label in sorted(set(labels) - {-1}):
                members = [indices[j] for j, v in enumerate(labels) if v == label]
                mean = vectors[members].astype("float64").mean(axis=0)
                mean /= max(float(np.linalg.norm(mean)), 1e-12)
                distances = 1 - np.sum(
                    vectors[members].astype("float64") * mean, axis=1
                )
                ordered = [members[j] for j in np.argsort(distances)]
                examples = []
                for i in dict.fromkeys(ordered[:3] + list(reversed(ordered[-2:]))):
                    sid = units[i]["segment_ids"][0]
                    examples.append(
                        {
                            "unit_id": units[i]["unit_id"],
                            "sid": sid,
                            "position": "center" if i in ordered[:3] else "boundary",
                            "text": segment_byid[sid]["text"],
                            "previous_sid": segment_byid[sid]["previous_sid"],
                            "next_sid": segment_byid[sid]["next_sid"],
                        }
                    )
                words = (
                    [word for word, _ in (topic.get_topic(label) or []) if word]
                    if hasattr(topic, "get_topic")
                    else []
                )
                record = {
                    "cluster_key": f"{role}:{label}",
                    "role": role,
                    "cluster_id": label,
                    "keywords": words,
                    "unique_inputs": len(members),
                    "segments": sum(len(units[i]["segment_ids"]) for i in members),
                    "member_sids": [
                        sid for i in members for sid in units[i]["segment_ids"]
                    ],
                    "representatives": examples,
                }
                representatives.append(record)
                tasks.append(
                    {
                        **record,
                        "status": "post_cluster_host_review_pending",
                        "required": "name, define, merge/split using original evidence; preserve unresolved noise and source roles",
                    }
                )
            write_jsonl(directory / "raw_clusters.jsonl", rows)
            write_json(directory / "representatives.json", representatives)
            write_json(
                directory / "naming_tasks.json",
                {
                    "tasks": representatives,
                    "noise_policy": "-1 remains unresolved pool; no forced names",
                },
            )
            manifest["groups"].append(info)
        write_jsonl(stage / "raw_clusters.jsonl", all_labels)
        write_json(stage / "naming_tasks.json", {"tasks": tasks})
        manifest["timings"].update(
            bertopic_seconds=time.monotonic() - t,
            total_algorithm_seconds=time.monotonic() - started,
        )
        manifest["counts"].update(
            clusters=sum(g["clusters"] for g in manifest["groups"]),
            noise_segments=sum(g["noise_segments"] for g in manifest["groups"]),
        )
        write_json(stage / "run_manifest.json", manifest)
        os.rename(stage, out)
        return manifest
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--scope", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    norm = sub.add_parser("normalize")
    norm.add_argument("--input", required=True)
    norm.add_argument("--output", required=True)
    fit = sub.add_parser("cluster")
    fit.add_argument("--input", required=True)
    fit.add_argument("--run-id", required=True)
    for name, default in [
        ("min-cluster-size", 20),
        ("min-samples", 5),
        ("n-neighbors", 15),
        ("batch-size", 32),
        ("context-chars", 120),
    ]:
        fit.add_argument("--" + name, type=int, default=default)
    args = parser.parse_args()
    root, _ = project.load_project(args)
    raw = _project_path(root, args.input).read_bytes()
    with project.lock(root):
        if args.command == "normalize":
            dest = _project_path(root, args.output)
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = json_bytes(normalize_conversations(json.loads(raw)))
            with dest.open("xb") as f:
                f.write(data)
            print("Normalized", dest.name)
        else:
            if not SLUG.fullmatch(args.run_id):
                raise ValueError("Invalid run ID")
            result = cluster_transcripts(
                root,
                json.loads(raw),
                raw,
                "analysis/" + args.run_id + "/clustering",
                run_id=args.run_id,
                min_cluster_size=args.min_cluster_size,
                min_samples=args.min_samples,
                n_neighbors=args.n_neighbors,
                batch_size=args.batch_size,
                context_chars=args.context_chars,
            )
            print(json.dumps(result["counts"]))


if __name__ == "__main__":
    main()
