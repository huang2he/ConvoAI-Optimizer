"""Full frozen local suite, separate from formal multi-turn evaluation."""

from pathlib import Path
import re
from uuid import uuid4
import quick_test as qt
import bridge
from optimizer import need, digest, save, read


def generate(prompt, batch, profile):
    client, model, params = qt.runtime(profile)
    rows = []
    for c in batch:
        rendered = re.sub(r"{{\s*([^{}\s]+)\s*}}", lambda m: c.variables[m[1]], prompt)
        history = [m.model_dump() for m in c.messages]
        result = client.chat.completions.create(
            model=model,
            messages=[dict(role="system", content=rendered), *history],
            extra_body=params,
        )
        choice = result.choices[0]
        need(
            choice.finish_reason == "stop" and choice.message.content,
            "incomplete completion",
        )
        rows.append(
            dict(
                id=c.id,
                source=c.source,
                version="candidate",
                key=uuid4().hex,
                messages=history,
                expected=c.expected,
                reply=choice.message.content,
                actual_model=result.model,
            )
        )
    return rows


def first(prompt, batch, profile):
    rows = bridge.answer_rows(
        [prompt, [c.model_dump() for c in batch], profile.read_text()],
        lambda: generate(prompt, batch, profile),
    )
    blind = [{k: r[k] for k in ("key", "messages", "expected", "reply")} for r in rows]
    verdicts = qt.judge(blind)
    for r in rows:
        v = verdicts[r.pop("key")]
        r.update(status=v.status, reason=v.reason)
    return rows


def evaluate(r, profile, out, lock):
    with bridge.workspace(out) as stage:
        return run(r, profile, stage, lock)


def run(r, profile, out, lock):
    out.mkdir(mode=0o700)
    suite = (
        qt.load_cases(Path("cases.json"))
        if r["mode"] != "first"
        else [qt.Case.model_validate(c) for c in read("cases.json")]
    )
    locked = dict(lock, **{"candidate.md": digest("candidate.md")})
    if r["mode"] != "compare":
        locked["mapping.json"] = digest("mapping.json")
    if r["mode"] == "first":
        locked["authoring-review.json"] = digest("authoring-review.json")
    save(out / "inputs.json", locked)
    candidate = Path("candidate.md").read_text()
    parent = Path("baseline.md").read_text() if r["mode"] != "first" else None
    rows = []
    for n in range(0, len(suite), 5):
        part = suite[n : n + 5]
        if parent is None:
            batch = first(candidate, part, profile)
        else:
            batch = qt.replay(parent, candidate, set(), part, profile)["rows"]
        save(out / f"rows-{n:05}.json", batch)
        rows.extend(batch)
    need(all(digest(k) == v for k, v in locked.items()), "input changed")
    expected = {
        (c.id, v)
        for c in suite
        for v in (["candidate", "parent"] if parent else ["candidate"])
    }
    need(
        len(rows) == len(expected)
        and {(r["id"], r["version"]) for r in rows} == expected,
        "partial suite",
    )
    statuses = {(t["id"], t["version"]): t["status"] for t in rows}
    bad = [c.id for c in suite if statuses[c.id, "candidate"] != "PASS"]
    regressions = [i for i in bad if statuses.get((i, "parent")) == "PASS"]
    unknown = [t["id"] for t in rows if t["status"] == "UNKNOWN"]
    summary = dict(
        mode=r["mode"],
        judge=bridge.backend(),
        cases=len(suite),
        candidate_not_pass=bad,
        regressions=regressions,
        unknown=unknown,
        formal="not_run",
        status="hold" if bad or unknown else "local_pass",
    )
    save(out / "summary.json", summary)
    need(summary["status"] == "local_pass", "see " + str(out / "summary.json"))
    return summary
