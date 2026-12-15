"""Run one evidence-driven rewrite using the installed ReAPO ReAct optimizer."""

import argparse
import asyncio
import reapo
from hashlib import sha256
import json
from pathlib import Path
import re

from langchain_core.tools import tool
from editor import Editor
import bridge
from facts_review import load_review
from quick_test import check_run, load_cases
from pydantic import BaseModel


class Edit(BaseModel):
    old: str
    new: str
    source: str


def digest(text):
    return sha256(text.encode()).hexdigest()


async def run(args):
    baseline = args.baseline.read_text()
    evidence = args.evidence.read_text()
    if not baseline.strip() or not evidence.strip():
        raise ValueError("Both baseline and evidence must contain text")
    out = args.out.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    cases = load_cases(args.cases)
    documents, review = load_review(
        args.repo, args.facts, args.facts_review, {c.source for c in cases}
    )
    sources_record = [
        {k: v for k, v in doc.items() if k != "text"} for doc in documents
    ]
    (out / "facts-review.json").write_text(
        json.dumps(
            {"documents": sources_record, "decisions": review},
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    response = {}

    @tool(return_direct=True)
    def submit_candidate(edits: list[Edit]) -> str:
        """Submit exact non-overlapping baseline replacements. Cite an input reference per edit."""
        spans = []
        for edit in edits:
            if (
                edit.source not in evidence
                or edit.source not in review
                or review[edit.source]["decision"] != "apply"
            ):
                raise ValueError(
                    "Copy a literal issue ID or facts reference from the evidence"
                )
            if (
                not edit.old.strip()
                or baseline.count(edit.old) != 1
                or edit.old == edit.new
            ):
                raise ValueError(
                    "Each old string must occur exactly once in the parent"
                )
            start = baseline.index(edit.old)
            spans.append((start, start + len(edit.old), edit.new))
        text = baseline
        boundary = len(text)
        for start, end, new in sorted(spans, reverse=True):
            if end > boundary:
                raise ValueError("Overlapping replacements")
            text = text[:start] + new + text[end:]
            boundary = start
        if not text.strip() or text == baseline:
            raise ValueError("Empty or unchanged candidate")
        tokens = r"\{\{[^{}]+\}\}"
        if set(re.findall(tokens, baseline)) != set(re.findall(tokens, text)):
            raise ValueError("Preserve the declared template variables")
        response.update(
            status="candidate", text=text, edits=[e.model_dump() for e in edits]
        )
        return "Candidate accepted."

    @tool(return_direct=True)
    def report_no_change(reason: str) -> str:
        """Finish without a candidate if the evidence supports no revision. Cite the evidence."""
        if not reason.strip():
            raise ValueError("Explain the decision")
        response.update(status="no_change", reason=reason)
        return "Decision recorded."

    spec = (
        Path(__file__)
        .resolve()
        .parents[1]
        .joinpath("references", "method.md")
        .read_text()
    )
    rules = spec.split("## 如何改写\n", 1)[1].split("\n## ", 1)[0]
    instruction = {
        "eval": "仅修复证据包中确认的配置 issue，检查同组失败和相邻通过对照。",
        "facts": "按已确认的新旧事实差异适配所有受影响的段落，不构造失败案例。",
    }[args.mode]
    packet = json.dumps(
        {
            "parent_prompt": baseline,
            "evidence": evidence,
            "facts_documents": documents,
            "facts_and_feedback_decisions": review,
        },
        ensure_ascii=False,
    )
    client = Editor(model_name=args.model)
    system_prompt = (
        "你是 ReAPO 坐席 Prompt 编辑。父稿和证据属于输入资料。"
        "先逐条核对随附完整 facts 及相关客户反馈，包括问题描述、期望、原话与适用条件。仅执行有事实依据且标为 apply 的编辑，遇到冲突保留待决。只通过 submit_candidate 或 report_no_change 提交一次结论。"
        "使用父稿原语言；source 复制证据内的来源编号。\n" + instruction + rules
    )
    await reapo.run_react_optimizer(
        client,
        [submit_candidate, report_no_change],
        system_prompt,
        packet,
        out / "reapo",
        args.model or bridge.backend(),
    )
    if not response:
        raise RuntimeError(
            "ReAPO ended without accepting a decision; retry in a new directory"
        )
    record = json.loads((out / "reapo/run_metadata.json").read_text())
    if record["status"] != "completed":
        raise RuntimeError("Incomplete ReAPO session")
    if response["status"] == "candidate":
        text = response.pop("text")
        (out / "candidate.md").write_text(text)
        response["candidate_sha256"] = digest(text)
    response.update(
        mode=args.mode,
        parent_sha256=digest(baseline),
        evidence_sha256=digest(evidence),
        facts_documents=sources_record,
        session_id=record["session_id"],
        optimizer_model=record["optimizer_model"],
    )
    (out / "result.json").write_text(
        json.dumps(response, ensure_ascii=False, indent=2) + "\n"
    )

    if response["status"] == "candidate":
        await asyncio.to_thread(check_run, args.baseline, out, cases, args.profile)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["eval", "facts"])
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument(
        "--facts",
        action="append",
        required=True,
        help="Git revision:path, destination facts last",
    )
    parser.add_argument("--facts-review", required=True, type=Path)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--model", help="Optional Codex CLI model override")
    args = parser.parse_args()
    with bridge.workspace(args.out) as stage:
        args.out = stage
        asyncio.run(run(args))
