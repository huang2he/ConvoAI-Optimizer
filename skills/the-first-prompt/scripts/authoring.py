"""Bind local authoring reviews to confirmed inputs. Never sends text to a service."""

import hashlib
import json
from pathlib import Path

from prompt_structure import blocks

SEMANTICS = (
    "object_consistency",
    "conditions_boundaries",
    "answer_relevance",
    "value_preservation",
    "rule_ownership",
)
SEVEN = (
    "direct_progress",
    "speaker_target",
    "asr_ambiguity",
    "semantic_ambiguity",
    "implausible_value",
    "nonliteral_intent",
    "critical_confirmation",
)


def need(value, message):
    if not value:
        raise ValueError(message)


def select(r):
    """The host interprets the goal, this function enforces the resulting choice."""
    if r.get("framework_authorization", "").strip():
        return "custom", Path(r["framework"])
    scene = r.get("scene", "general")
    need(scene in ("sales", "general", "unclear"), "unknown scene")
    if scene == "sales":
        need(r.get("conversion_evidence", "").strip(), "cite the conversion goal")
    name = "sales" if scene == "sales" else "general"
    assets = Path(__file__).resolve().parents[1] / "assets"
    return name, assets / f"{name}.md"


def review(r, text, record):
    configured, _ = select(r)
    need("待补充" not in text and "【" not in text, "resolve writing placeholders")
    if configured == "general":
        need(list(blocks(text)) == r["headings"], "general module order")
        need(
            "〔" not in text and "〕" not in text,
            "resolve general template placeholders",
        )
    else:
        for section in text.split("\n# "):
            need(section.partition("\n")[2].strip(), "empty section")
    need(
        record["prompt_sha256"] == hashlib.sha256(text.encode()).hexdigest(),
        "review belongs to another draft",
    )
    docs = {k: Path(r[k]).read_text() for k in ("map", "framework", "facts", "style")}
    docs.update(
        {
            k: Path(v).read_text()
            for k, v in r.get("materials", {}).items()
            if k not in docs
        }
    )
    evidence = record["evidence"]
    for key, source in evidence.items():
        quote = source["quote"]
        need(
            key and quote.strip() and quote in docs[source["doc"]],
            "unverified evidence " + key,
        )

    def cite(row, name):
        need(
            row["evidence_ids"] and set(row["evidence_ids"]) <= evidence.keys(),
            "missing evidence " + name,
        )
        need(row["reason"].strip(), "missing rationale " + name)

    def anchor(row, name):
        need(
            row["prompt_anchor"].strip() and row["prompt_anchor"] in text,
            "no draft anchor " + name,
        )

    for key in ("call_goal", "seat_profile", "greeting", *SEMANTICS):
        item = record["checks"][key]
        cite(item, key)
        anchor(item, key)
        need(item["result"] == "pass", "unresolved " + key)
    for card in record.get("bindings", []):
        source = evidence[card["evidence_id"]]
        selected = card["selected_text"]
        need(
            selected.strip() and selected in source["quote"] and selected in text,
            "selected wording changed",
        )
    if "topic_ids" in r:
        rows = record["coverage"]
        need(
            len(rows) == len(set(r["topic_ids"]))
            and {t["id"] for t in rows} == set(r["topic_ids"]),
            "topic coverage mismatch",
        )
        for row in rows:
            cite(row, row["id"])
            need(row["status"] in ("prompt", "excluded"), "pending topic " + row["id"])
            if row["status"] == "prompt":
                anchor(row, row["id"])
    inp = record["input_review"]
    seen = set()
    for c in inp["cases"]:
        key = c["capability"]
        need(
            key in SEVEN and c["result"] in ("pass", "not_applicable"),
            "unresolved input " + key,
        )
        need(c["reason"].strip(), "missing reason " + key)
        if c["result"] == "not_applicable":
            cite(c, key)
        else:
            anchor(c, key)
            need(
                all(
                    c[f].strip()
                    for f in (
                        "context",
                        "user_text",
                        "expected_action",
                        "expected_state",
                    )
                ),
                "incomplete input walkthrough " + key,
            )
        seen.add(key)
    need(seen == set(SEVEN), "missing input walkthrough " + str(set(SEVEN) - seen))
    warnings = []
    return dict(
        profile=configured,
        warnings=warnings,
        text_walkthrough="record_checked",
        semantic_quality_certified=False,
        formal_replay="not_assessed",
    )


def check_draft(r, text):
    review_path = Path("authoring-review.json")
    need(
        review_path.exists(),
        "prepare authoring-review.json per the-first-prompt/references/checks.md",
    )
    return review(r, text, json.loads(review_path.read_text()))
