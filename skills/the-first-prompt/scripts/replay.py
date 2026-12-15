"""Portable first prompt replay. Freeze the suite, then run both histories and probes."""

import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "convoai-optimizer/scripts")
)
from optimizer import read, save, digest, need, inputs, check
from quick_test import runtime


def perform(batch, ask):
    for case in batch:
        sid = case["id"]
        if case["kind"] == "probe":
            for i in range(3):
                yield ask(case, case["messages"], "probe", i, 0, case["expected"])
            continue
        for mode in ("full", "turn"):
            for i in range(3):
                history = []
                if mode == "full":
                    if case.get("model_opening"):
                        greeting = ask(
                            case, [], "opening", i, 0, case["opening_expected"]
                        )["reply"]
                    else:
                        greeting = case["opening"]
                    if greeting:
                        history.append(dict(role="assistant", content=greeting))
                for j, m in enumerate(case["messages"]):
                    if m["role"] != "user":
                        continue
                    history.append(m)
                    context = (
                        history[:] if mode == "full" else case["messages"][: j + 1]
                    )
                    row = ask(case, context, mode, i, j + 1, case["checks"][str(j + 1)])
                    yield row
                    history.append(dict(role="assistant", content=row["reply"]))


def run(profile, out):
    req = read("request.json")
    need(
        req["mode"] == "first" and inputs(req) == read("frozen.json"),
        "frozen first required",
    )
    check(req, "candidate.md")
    need("replay.json" in read("frozen.json"), "freeze replay.json before drafting")
    batch = read("replay.json")
    for c in batch:
        need(
            c["kind"] in ("call", "probe")
            and c["id"]
            and c["source"]
            and isinstance(c["holdout"], bool),
            "invalid case",
        )
        messages = c["messages"]
        need(
            messages
            and all(
                t["role"] in ("user", "assistant") and t["content"].strip()
                for t in messages
            ),
            "invalid input",
        )
        if c["kind"] == "probe":
            need(
                messages[-1]["role"] == "user" and c["expected"].strip(),
                "missing probe trigger",
            )
        else:
            keys = {str(j + 1) for j, t in enumerate(messages) if t["role"] == "user"}
            need(
                keys and keys == set(c["checks"]) and all(c["checks"].values()),
                "missing or mismatched criteria",
            )
            need(
                all(a["role"] != b["role"] for a, b in zip(messages, messages[1:])),
                "merge adjacent turns",
            )
            need(
                c.get("opening_expected") if c.get("model_opening") else "opening" in c,
                "opening required",
            )
    need(
        len({c["id"] for c in batch}) == len(batch)
        and any(c["kind"] == "call" for c in batch),
        "missing call or duplicate id",
    )
    client, model, parameters = runtime(profile)
    prompt = Path("candidate.md").read_text()
    out.mkdir(mode=0o700)
    lock = {f: digest(f) for f in ("replay.json", "candidate.md", "frozen.json")}
    save(out / "lock.json", lock)
    count = 0

    def ask(c, h, mode, i, j, expected):
        nonlocal count
        rendered = re.sub(
            r"{{\s*([^{}\s]+)\s*}}", lambda m: c["variables"][m[1]], prompt
        )
        response = client.chat.completions.create(
            model=model,
            messages=[dict(role="system", content=rendered), *h],
            extra_body=parameters,
        )
        answer = response.choices[0]
        need(
            answer.finish_reason == "stop" and answer.message.content,
            "incomplete reply",
        )
        row = dict(
            id=c["id"],
            source=c["source"],
            holdout=c["holdout"],
            mode=mode,
            repeat=i + 1,
            turn=j,
            history=h,
            reply=answer.message.content,
            model=response.model,
            expected=expected,
        )
        count += 1
        save(out / f"{count:06}.json", row)
        return row

    for row in perform(batch, ask):
        pass
    need(all(digest(k) == v for k, v in lock.items()), "replay inputs changed")
    save(
        out / "summary.json",
        dict(calls=count, model=model, status="awaiting_review", formal="not_run"),
    )


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    run(a.profile, a.out)
