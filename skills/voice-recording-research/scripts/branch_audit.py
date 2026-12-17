#!/usr/bin/env python3
"""Local transcript scan and evidence-backed branch selection for a cluster run."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unicodedata

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from transcript_analysis import (
    SLUG,
    build_segments,
    write_json,
    write_jsonl,
    _project_path,
)
from branch_xmind import export_map

PHONE = re.compile(
    r"(?<!\d)(?:\+?86[ -]?)?1[3-9](?:[ -]?\d){9}(?!\d)|[\w.+-]+@[\w.-]+\.\w+"
)
BROKEN = re.compile(
    r"\[object Object\]|\ufffd|\x00|^\s*(?:null|undefined|nan)\s*$", re.I
)
STOP = {"damaged", "unknown", "sensitive", "empty"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def needed(row, key):
    value = row.get(key)
    require(isinstance(value, str) and value.strip(), "Missing text: " + key)
    return value


def keyed(items):
    result = {}
    for item in items:
        key = needed(item, "id")
        require(
            key not in result and SLUG.fullmatch(key), "Bad or duplicate ID: " + key
        )
        result[key] = item
    return result


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def ingest(folder, stage):
    """Keep empty calls in inventory, never infer roles or fabricate turns."""
    calls, inventory, seen = [], [], set()
    for path in sorted(folder.glob("*.json")):
        require(not path.is_symlink(), "Linked input: " + path.name)
        raw = path.read_bytes()
        obj = json.loads(raw)
        cid = needed(obj, "call_id")
        require(cid not in seen, "Duplicate call: " + cid)
        seen.add(cid)
        turns = obj["transcripts"]["workbook_asr"]
        require(isinstance(turns, list), "Expected workbook_asr list: " + cid)
        inventory.append(
            dict(id=cid, file=path.name, sha256=digest(raw), rows=len(turns))
        )
        if not turns:
            continue
        messages = []
        for i, t in enumerate(turns, 1):
            text = t.get("text")
            source = dict(
                file=path.name,
                row=i,
                start=t.get("start_seconds"),
                end=t.get("end_seconds"),
            )
            messages.append(
                dict(
                    message_id=f"{cid}:m{i:04d}",
                    role=t.get("speaker") or "unknown",
                    content=text if isinstance(text, str) else "",
                    source=source,
                )
            )
        calls.append(dict(conversation_id=cid, messages=messages))
    require(inventory, "No input JSON files")
    write_json(stage / "inventory.json", inventory)
    write_json(stage / "calls.json", dict(conversations=calls))
    return dict(
        files=len(inventory),
        empty=len(inventory) - len(calls),
        rows=sum(x["rows"] for x in inventory),
    )


def load_run(root, run):
    folder = _project_path(root, f"analysis/{run}/clustering")

    def read(name):
        return _project_path(root, folder / name).read_bytes()

    m = json.loads(read("run_manifest.json"))
    raw = read("source-conversations.json")
    require(
        m["run_id"] == run and digest(raw) == m["conversations_sha256"],
        "Run/source mismatch",
    )
    conv, seg, ex = build_segments(json.loads(raw), m["parameters"]["context_chars"])
    require(
        seg == list(map(json.loads, read("segments.jsonl").splitlines())),
        "Segment/source mismatch",
    )
    require(ex == json.loads(read("excluded-messages.json")), "Exclusion mismatch")
    roles = {r["sid"]: r["role"] for r in seg}
    clusters = {}
    for item in map(json.loads, read("raw_clusters.jsonl").splitlines()):
        for sid in item["segment_ids"]:
            require(
                sid not in clusters and roles.get(sid) == item["role"],
                "Bad cluster binding: " + sid,
            )
            clusters[sid] = (
                item["cluster_key"],
                item["unit_id"] in m["truncated_unit_ids"],
            )
    require(roles.keys() == clusters.keys(), "Incomplete cluster bindings")
    return m, conv["conversations"], seg, ex, clusters


def compile_terms(config):
    compiled = {}
    for name, terms in config.get("topics", {}).items():
        require(
            name
            and isinstance(terms, list)
            and terms
            and all(isinstance(t, str) and t.strip() for t in terms),
            "Invalid topic: " + name,
        )
        compiled[name] = re.compile("|".join(re.escape(t) for t in terms), re.I)
    for name, pattern in config.get("patterns", {}).items():
        require(
            name not in compiled and name and isinstance(pattern, str),
            "Duplicate or invalid topic",
        )
        compiled[name] = re.compile(pattern, re.I)
        require(not compiled[name].search(""), "Empty match: " + name)
    require(compiled, "Supply business topics or patterns")
    return compiled


def flags(text, role, limit):
    f = []
    if not text.strip():
        f.append("empty")
    if BROKEN.search(text):
        f.append("damaged")
    if role == "unknown":
        f.append("unknown")
    if PHONE.search(text):
        f.append("sensitive")
    if len(text) > limit:
        f.append("long")
    if re.search(r"(?:客户|坐席|销售|客服|用户)\s*[:：]", text):
        f.append("mixed")
    if role == "assistant" and re.search(
        "我是机主的|我正在开车|别再给我打|你们是骗子", text
    ):
        f.append("role_check")
    if role == "user" and re.search("我教您|我给您安排|您点一下|给您发货", text):
        f.append("role_check")
    if re.search(r"(.{4,16})\1{2,}", text):
        f.append("repeat")
    return f


def ruleset(config):
    rules = keyed(config.get("rules", []))
    for rid, r in rules.items():
        needed(r, "source")
        needed(r, "fact")
        require(
            r.get("status") in ("current", "historical", "uncertain"),
            "Missing rule status: " + rid,
        )
    return rules


def scan(root, run, config, inventory=None):
    m, convs, segments, excluded, clusters = load_run(root, run)
    terms = compile_terms(config)
    rules = ruleset(config)
    blockers = {
        k: re.compile(v["flag_regex"], re.I)
        for k, v in rules.items()
        if v.get("flag_regex")
    }
    rows = {}
    counts = Counter()
    topics = Counter()
    hits = defaultdict(set)
    calls = {c["conversation_id"]: len(c["messages"]) for c in convs}
    if inventory is not None:
        all_calls = {k: x["rows"] for k, x in keyed(inventory).items()}
        require(
            calls == {k: n for k, n in all_calls.items() if n > 0}, "Inventory mismatch"
        )
        calls = all_calls
    for x in segments:
        sid = x["sid"]
        text = x["text"]
        role = x["role"]
        cid = x["conversation_id"]
        cluster, truncated = clusters[sid]
        tags = [name for name, pattern in terms.items() if pattern.search(text)]
        checks = flags(text, role, config.get("long_chars", 160))
        if truncated:
            checks.append("truncated_embedding")
        if not tags:
            checks.append("unmatched")
        if cluster.endswith(":-1"):
            checks.append("outlier")
        if role == "assistant" and len(text.strip()) <= 3:
            checks.append("short")
        conflicts = [k for k, p in blockers.items() if p.search(text)]
        if conflicts:
            checks.append("rule_check")
        counts.update(checks)
        topics.update(tags)
        for name in tags:
            hits[name].add(cid)
        rows[sid] = {
            **{k: v for k, v in x.items() if k != "encoding_input"},
            "topics": tags,
            "cluster": cluster,
            "flags": checks,
            "rule_hits": conflicts,
        }
    chains = []
    # Consecutive same-speaker ASR rows stay distinct. Never skip unknowns or cross call boundaries.
    for conv in convs:
        groups = []
        for msg in conv["messages"]:
            role = msg["role"]
            sid = msg["message_id"]
            if sid not in rows:
                role = "barrier"
            if not groups or groups[-1][0] != role:
                groups.append((role, []))
            groups[-1][1].append(sid)
        for i, (role, sids) in enumerate(groups):
            if role != "user":
                continue

            def after(offset, expected, groups=groups, i=i):
                return (
                    groups[i + offset][1]
                    if i + offset < len(groups) and groups[i + offset][0] == expected
                    else []
                )

            chains.append(
                dict(
                    call=conv["conversation_id"],
                    customer=sids,
                    response=after(1, "assistant"),
                    feedback=after(2, "user") if after(1, "assistant") else [],
                )
            )
    report = dict(
        run_id=run,
        source_sha256=m["conversations_sha256"],
        calls=len(calls),
        empty_calls=[k for k, n in calls.items() if not n],
        segments=len(rows),
        excluded=len(excluded),
        roles=Counter(r["role"] for r in rows.values()),
        flags=counts,
        customer_groups=len(chains),
        without_direct_reply=sum(not c["response"] for c in chains),
        topics={k: dict(segments=topics[k], calls=len(hits[k])) for k in terms},
    )
    return report, rows, chains, excluded


def select(config, rows, review):
    rules = ruleset(config)
    docs = keyed(config.get("documents", []))
    branches = keyed(review["branches"])
    require(
        not set(branches).intersection({"END", "WAIT", "RESUME"}), "Reserved branch ID"
    )
    require(branches, "Empty review")
    decisions = []
    for id, b in branches.items():
        for field in ("sheet", "scene", "action", "reason"):
            needed(b, field)
        status = b["status"]
        require(status in ("live", "internal", "gap", "review"), "Invalid status " + id)
        for sid in b.get("evidence", []):
            require(sid in rows, "Unknown evidence: " + sid)
        refs = b.get("rules", [])
        require(all(k in rules for k in refs), "Unresolved rule in " + id)
        require(
            status != "live" or refs,
            "Live branches require current business rules: " + id,
        )
        require(refs or b.get("evidence"), "Missing source evidence: " + id)
        b["basis"] = [
            dict(id=k, **{f: rules[k][f] for f in ("source", "fact", "status")})
            for k in refs
        ]
        require(b.get("next") or status != "live", "Missing next step: " + id)
        for edge in b.get("next", []):
            needed(edge, "when")
            dest = needed(edge, "to")
            require(
                dest in branches or dest in ("END", "WAIT", "RESUME"),
                "Unknown destination " + dest,
            )
            require(
                not (
                    status == "live"
                    and dest in branches
                    and branches[dest]["status"] == "review"
                ),
                "Live route leads to historical material",
            )
        candidates = b.get("candidates", [])
        require(
            not candidates or status in ("live", "review"),
            "Internal and gap branches cannot have speech",
        )
        ranked = []
        for c in candidates:
            require(
                set(c) <= {"sid", "doc", "when", "fit", "clarity", "reject", "checked"},
                "Invalid candidate fields in " + id,
            )
            require(
                bool(c.get("sid")) != bool(c.get("doc")), "Exactly one source required"
            )
            when = needed(c, "when")
            if c.get("sid"):
                k = c["sid"]
                x = rows[k]
                require(x["role"] == "assistant", "Non-agent candidate: " + k)
                text = x["text"]
                loc = f"{x['conversation_id']} · 第 {x['message_index'] + 1} 条 · {k}"
                kind = "转写原话"
                checks = list(x["flags"])
            else:
                k = c["doc"]
                x = docs[k]
                text = needed(x, "text")
                loc = needed(x, "source")
                kind = "业务原文"
                checks = flags(text, "assistant", config.get("long_chars", 160))
                if x.get("verified") is not True:
                    checks.append("unverified")
            conflict = [
                rid
                for rid, r in rules.items()
                if r.get("flag_regex") and re.search(r["flag_regex"], text, re.I)
            ]
            invalid = sorted(set(checks) & STOP)
            review_flags = sorted(
                set(checks)
                & {
                    "role_check",
                    "mixed",
                    "long",
                    "short",
                    "truncated_embedding",
                    "repeat",
                }
            )
            if status == "live":
                invalid.extend(r for r in refs if rules[r]["status"] != "current")
                invalid.extend(conflict)
                if "unverified" in checks:
                    invalid.append("unverified")
                if review_flags and not str(c.get("checked") or "").strip():
                    invalid.extend(review_flags)
            for attr in ("fit", "clarity"):
                require(
                    type(c.get(attr)) is int and 1 <= c[attr] <= 5, "Scores must be 1–5"
                )
            if c.get("reject"):
                needed(c, "reject")
            if c.get("fit") == 1:
                invalid.append("poor_fit")
            item = dict(
                branch=id,
                kind=kind,
                key=k,
                source=loc,
                when=when,
                fit=c["fit"],
                clarity=c["clarity"],
                checks=checks,
                conflicts=conflict,
                checked=c.get("checked", ""),
                decision=c.get("reject") or ",".join(invalid),
            )
            decisions.append(item)
            if not item["decision"]:
                ranked.append((item, text))
        b.pop("candidates", None)
        b["choices"] = []
        seen = set()
        for item, text in sorted(
            ranked,
            key=lambda p: (-p[0]["fit"], p[0]["kind"] != "业务原文", -p[0]["clarity"]),
        ):
            fingerprint = re.sub(
                r"[^\w]", "", unicodedata.normalize("NFKC", text)
            ).lower()
            if not fingerprint or fingerprint in seen:
                item["decision"] = "duplicate"
                continue
            if len(seen) == 3:
                item["decision"] = "beyond_top3"
                continue
            seen.add(fingerprint)
            item["decision"] = "selected" if status == "live" else "review_only"
            b["choices"].append({**item, "text": text})
        if status == "live" and not b["choices"]:
            b.pop("shortfall", None)
            b["status"] = "gap"
            b["reason"] = "无通过核验的完整原句。" + b["reason"]
    for b in branches.values():
        if b["status"] == "live" and len(b["choices"]) < 3:
            needed(b, "shortfall")
    return list(branches.values()), decisions


def main():
    import research_project as project

    p = argparse.ArgumentParser(description=__doc__)
    for key in ("project", "scope", "output"):
        p.add_argument("--" + key, required=True)
    sub = p.add_subparsers(dest="mode", required=True)
    sub.add_parser("ingest").add_argument("--input", required=True)
    for mode in ["scan", "build"]:
        sp = sub.add_parser(mode)
        sp.add_argument("--run-id", required=True)
        sp.add_argument("--config", required=True)
        sp.add_argument("--inventory")
        if mode == "build":
            sp.add_argument("--review", required=True)
    a = p.parse_args()
    root, _ = project.load_project(a)

    def path(value):
        return _project_path(root, value)

    with project.lock(root):
        target = path(a.output)
        require(not target.exists(), "Choose a fresh output directory")
        target.parent.mkdir(parents=True, exist_ok=True)
        stage = Path(tempfile.mkdtemp(dir=target.parent, prefix=".branch-"))
        try:
            if a.mode == "ingest":
                report = ingest(path(a.input), stage)
            else:
                require(SLUG.fullmatch(a.run_id), "Unsafe run ID")
                cfg = path(a.config).read_bytes()
                config = json.loads(cfg)
                inv = (
                    json.loads(path(a.inventory).read_bytes()) if a.inventory else None
                )
                report, rows, chains, excluded = scan(root, a.run_id, config, inv)
                report["config_sha256"] = digest(cfg)
                report["inventory_sha256"] = (
                    digest(path(a.inventory).read_bytes()) if a.inventory else None
                )
                if a.mode == "scan":
                    write_jsonl(stage / "turns.jsonl", rows.values())
                    write_jsonl(stage / "chains.jsonl", chains)
                    queue = defaultdict(list)
                    for chain in chains:
                        topics = {
                            topic
                            for sid in chain["customer"]
                            for topic in rows[sid]["topics"]
                        }
                        for topic in sorted(topics) or [None]:
                            queue[topic].append(chain["customer"][0])
                    write_json(
                        stage / "topic-index.json",
                        [
                            dict(topic=t, customer_group_starts=ids)
                            for t, ids in sorted(
                                queue.items(), key=lambda pair: len(pair[1])
                            )
                        ],
                    )
                    write_json(stage / "excluded.json", excluded)
                    write_json(
                        stage / "review-template.json",
                        {
                            k: report[k]
                            for k in (
                                "run_id",
                                "source_sha256",
                                "config_sha256",
                                "inventory_sha256",
                            )
                        }
                        | {"branches": []},
                    )
                else:
                    raw = path(a.review).read_bytes()
                    review = json.loads(raw)
                    for k in (
                        "run_id",
                        "source_sha256",
                        "config_sha256",
                        "inventory_sha256",
                    ):
                        require(review[k] == report[k], "Review mismatch: " + k)
                    branches, decisions = select(config, rows, review)
                    report.update(
                        review_sha256=digest(raw),
                        branch_counts=Counter(b["status"] for b in branches),
                        selected=sum(
                            len(b["choices"]) for b in branches if b["status"] == "live"
                        ),
                    )
                    live = [b for b in branches if b["status"] == "live"]
                    report["choices_per_live_action"] = Counter(
                        len(b["choices"]) for b in live
                    )
                    report["distinct_live_texts"] = len(
                        {v["text"] for b in live for v in b["choices"]}
                    )
                    report["decision_counts"] = Counter(
                        d["decision"] for d in decisions
                    )
                    write_json(stage / "branches.json", branches)
                    write_jsonl(stage / "decisions.jsonl", decisions)
                    export_map(
                        stage / "branches.xmind",
                        config.get("title", "通话分支审计"),
                        branches,
                        report,
                    )
            write_json(stage / "report.json", report)
            require(not target.exists(), "Output collision")
            stage.rename(target)
        finally:
            if stage.exists():
                shutil.rmtree(stage)
    print(json.dumps(dict(output=str(target), **report), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, re.error) as exc:
        sys.exit("Audit failed: " + str(exc))
