"""Load full, versioned business facts and check the optimizer's source review."""

import hashlib
import json
from pathlib import Path
import re
import subprocess


def load_review(repo, refs, review_path, case_sources):
    documents = []
    for ref in dict.fromkeys(refs):
        if ref.startswith("file:"):
            name = ref[5:]
            data = Path(name).read_bytes()
            if not data.strip():
                raise ValueError("Empty facts snapshot")
            documents.append(
                dict(
                    ref=ref,
                    path=name,
                    sha256=hashlib.sha256(data).hexdigest(),
                    text=data.decode(),
                )
            )
            continue
        rev, sep, name = ref.partition(":")
        if not sep or not re.fullmatch(r"[a-fA-F0-9]{7,64}", rev):
            raise ValueError("Use an immutable Git revision:path for --facts")
        commit = subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "--verify", rev + "^{commit}"],
            text=True,
        ).strip()
        data = subprocess.check_output(
            ["git", "-C", str(repo), "show", commit + ":" + name]
        )
        body = data.decode()
        if not body.strip():
            raise ValueError(f"Empty facts document: {ref}")
        documents.append(
            dict(
                ref=ref,
                commit=commit,
                path=name,
                sha256=hashlib.sha256(data).hexdigest(),
                text=body,
            )
        )
    review = json.loads(Path(review_path).read_text())
    if not isinstance(review, dict) or not case_sources <= review.keys():
        raise ValueError("Every case source needs a facts/feedback decision")
    by_ref = {doc["ref"]: doc for doc in documents}
    for source, item in review.items():
        if (
            item["decision"] not in ("apply", "hold", "covered")
            or not item["rationale"].strip()
        ):
            raise ValueError(f"{source}: missing decision or rationale")
        if not item["citations"]:
            raise ValueError(f"{source}: cite the governing facts or relevant feedback")
        for cite in item["citations"]:
            doc = by_ref[cite["ref"]]
            lines = doc["text"].splitlines()
            line, quote = cite["line"], cite["quote"]
            if not (
                1 <= line <= len(lines) and quote.strip() and quote in lines[line - 1]
            ):
                raise ValueError(
                    f"{source}: citation does not match {doc['path']}:{line}"
                )
            if cite["kind"] not in ("条款", "客户反馈"):
                raise ValueError(f"{source}: unknown citation kind")
        if not any(c["kind"] == "客户反馈" for c in item["citations"]):
            if not item.get("feedback_search", "").strip():
                raise ValueError(
                    f"{source}: cite relevant feedback or document the search and its outcome"
                )
        if item["decision"] == "apply" and not any(
            c["ref"] == documents[-1]["ref"] for c in item["citations"]
        ):
            raise ValueError(
                f"{source}: confirm the change against the destination facts version"
            )
    return documents, review
