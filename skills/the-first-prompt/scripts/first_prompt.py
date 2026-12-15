"""First prompt checks for transcripts, maps and drafts. No model calls."""

import argparse
import hashlib
import html
import json
import os
import re
from pathlib import Path


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(name):
    return json.loads(Path(name).read_text())


def write(name, data):
    with Path(name).open("x", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2))


def rank():
    rows = []
    calls = read("calls.json")
    ids = set()
    for call in calls:
        sid = call["id"]
        need(sid and sid not in ids and call["source"], "missing or duplicate call")
        ids.add(sid)
        turns = call["turns"]
        need(
            all(
                t["role"] in ("assistant", "user") and t["content"].strip()
                for t in turns
            ),
            "invalid turn",
        )
        if call.get("holdout"):
            continue
        users = [i for i, t in enumerate(turns) if t["role"] == "user"]
        rows.append(
            dict(
                id=sid,
                source=call["source"],
                customers=len(users),
                total=len(turns),
                chains=[
                    dict(turn=i + 1, context=turns[max(0, i - 1) : i + 3])
                    for i in users
                ],
            )
        )
    write("research.json", sorted(rows, key=lambda r: (-r["customers"], -r["total"])))


def index(rows):
    result = {r["id"]: r for r in rows}
    need(result and all(result) and len(result) == len(rows), "empty or duplicate IDs")
    return result


def build():
    data = read("blueprint.json")
    goal = data["goal"]
    for key in ("success", "evidence", "opening", "first_action", "confirmed_by"):
        need(goal[key].strip(), "confirm " + key)
    topics = index(data["topics"])
    steps = index(data["flow"])
    path = data["minimal_path"]
    need(path and set(path) <= steps.keys() and "END" not in steps, "unknown path")
    calls = (
        {c["id"]: c for c in read("calls.json") if not c.get("holdout")}
        if Path("calls.json").exists()
        else {}
    )
    for topic in topics.values():
        need(topic["source"] and topic["concern"], "missing topic evidence")
    touched = set()
    exits = {}
    for k, row in steps.items():
        for field in ("enter", "action", "complete"):
            need(row[field].strip(), k + " missing " + field)
        need(set(row["topics"]) <= topics.keys(), "unmapped topic")
        touched.update(row["topics"])
        exits[k] = {r["to"] for r in row["routes"]}
        need(
            exits[k]
            and exits[k] <= (set(steps) | {"END"})
            and all(r["when"].strip() for r in row["routes"]),
            k + " invalid route",
        )
        need(row.get("cards") or row.get("wording_gap"), k + " missing wording")
        for card in row.get("cards", []):
            turn = card["turn"]
            need(turn > 0, "turn starts at one")
            original = calls[card["sid"]]["turns"][turn - 1]
            restored = re.sub(
                r"【([^】]+)】", lambda m: card["slots"][m[1]], card["base_text"]
            )
            need(
                original["role"] == "assistant" and restored == original["content"],
                "whole turn mismatch",
            )
            need(card["status"] in ("confirmed", "pending"), "unknown card status")
            if card["status"] == "pending":
                need(card.get("usage_issue"), "missing issue")
    need(touched == topics.keys(), "orphan topics")
    for k, v in zip(path, path[1:] + ["END"]):
        need(v in exits[k], "broken minimal path")
    seen = {path[0]}
    ends = {"END"}
    for _ in steps:
        seen.update(set().union(*(exits.get(k, set()) for k in list(seen))))
        ends.update({k for k, v in exits.items() if v & ends})
    need(set(steps) <= seen & ends, "unreachable step or no exit")
    write("map.json", data)
    page = '<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>话术地图</title><style>body{font:16px/1.7 system-ui;margin:4% auto;padding:1rem;max-width:52rem}pre{white-space:pre-wrap;overflow-wrap:anywhere}article{background:#f3f5f8;border-radius:14px;padding:1em;margin-bottom:1em}</style>'
    for title, rows in [
        ("通话目标", [goal]),
        ("客户话题", data["topics"]),
        ("通话流程 · " + " → ".join(path), data["flow"]),
    ]:
        page += "<h2>" + html.escape(title) + "</h2>"
        for row in rows:
            page += (
                "<article><pre>"
                + html.escape(json.dumps(row, ensure_ascii=False, indent=2))
                + "</pre></article>"
            )
    with Path("map.html").open("x", encoding="utf8") as f:
        f.write(page)


def sections(path):
    from prompt_structure import is_general, blocks

    text = Path(path).read_text()
    if is_general(text):
        return blocks(text)
    chunks = re.split(r"^# +(.+?) *$", text, flags=re.M)
    result = dict(zip(chunks[1::2], chunks[2::2]))
    need(result and len(result) == len(chunks) // 2, "missing or duplicate module")
    return result


def merge():
    r = read("request.json")
    drafts = [sections(p) for p in ["host.md", "peer.md", "candidate.md"]]
    names = r["headings"]
    rows = read("decisions.json")
    need(
        all(list(d) == names for d in drafts) and [x["module"] for x in rows] == names,
        "module order",
    )
    need(
        len(set(r["authors"])) == 2 and all(r["authors"]),
        "identify independent authors",
    )
    for row in rows:
        need(
            row["take"] in ("host", "peer", "combine", "same")
            and row["reason"].strip(),
            "missing decision",
        )
        for key, draft in zip(("host_anchor", "peer_anchor", "final_anchor"), drafts):
            need(row[key].strip() and row[key] in draft[row["module"]], "bad " + key)
    return {
        f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
        for f in ["host.md", "peer.md", "candidate.md", "decisions.json", "frozen.json"]
    }


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["rank", "map", "merge", "native"])
    step = parser.parse_args().step
    if step == "native":
        root = Path(
            os.environ.get("AGORA_SKILLS_HOME", Path.home() / ".agents/skills")
        ).expanduser()
        for rel in [
            "voice-project/SKILL.md",
            "voice-recording-research/SKILL.md",
            "voice-business-grill/SKILL.md",
            "voice-flow-design/SKILL.md",
            "voice-wording-extraction/SKILL.md",
            "voice-wording-map/SKILL.md",
            "voice-prompt-authoring/scripts/whole_prompt.py",
            "voice-prompt-release/SKILL.md",
            "voice-project/../../shared/voice/scripts/local_replay.py",
        ]:
            f = (root / rel).resolve()
            need(f.is_file(), "missing " + str(f))
            print(f)
    elif step == "rank":
        rank()
    elif step == "map":
        build()
    else:
        write("merge.json", merge())
