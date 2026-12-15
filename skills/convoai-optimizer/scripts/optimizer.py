"""Local Optimizer checks. No publishing or inbox writes. Only rewrite/test invoke models."""

from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter

ENGINE = Path(__file__).resolve().parents[2] / "optimizer-loop-runner" / "scripts"
sys.path.insert(0, str(ENGINE))
MODES = dict(
    first="the-first-prompt",
    diagnose="optimizer-loop-runner",
    eval="optimizer-loop-runner",
    facts="optimizer-loop-runner",
    reframe="reframe-after-rounds",
)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    with Path(path).open("x", encoding="utf8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fields(row, keys):
    for key in keys.split():
        need(row.get(key) and str(row[key]).strip(), "missing " + key)


def single(rows, key="id"):
    index = {r[key]: r for r in rows}
    need(len(index) == len(rows) and all(index), "duplicate or empty " + key)
    return index


def route(r):
    fields(r, "project mode facts policy basis")
    text = Path(r["facts"]).read_text()
    need(text.strip(), "empty facts")
    mode = r["mode"]
    policy = r["policy"]
    need(policy in ("allow", "review", "calibrate"), "unknown policy")
    need(r.get("scope", "local") in ("local", "review"), "invalid scope")
    registry = (
        Path(
            os.environ.get(
                "OPTIMIZER_CONFIG_HOME", Path.home() / ".config/convoai-optimizer"
            )
        )
        / "policies.json"
    )
    source = r["basis"]
    if registry.exists():
        for entry in read(registry):
            identity = r.get("project_id", r["project"])
            if identity not in (entry.get("project_id"), entry["name"]):
                continue
            rule = entry["versions"].get(digest(r["facts"]))
            if rule is None:
                policy, source = (
                    "review",
                    "unrecognized revision, review project policy",
                )
            else:
                policy, source = rule["policy"], rule["basis"]
                need(
                    policy in ("allow", "calibrate", "review"),
                    "unknown registered policy",
                )
                if policy == "allow" and r["policy"] != "allow":
                    policy, source = r["policy"], r["basis"]
            break
    if mode == "first":
        from authoring import select

        select(r)
    project_policy = policy
    if r.get("owner_instruction"):
        fields(r["owner_instruction"], "quote ref")
        if policy == "calibrate" and r["policy"] != "review":
            policy = "allow"
    if r.get("scope") == "review" or r["policy"] == "review":
        policy = "review"
    if mode == "diagnose" and policy == "allow":
        policy = "review"
    if mode == "reframe" and policy == "allow":
        triggers = r.get("triggers", [])
        if not triggers:
            policy = "review"
        for t in triggers:
            fields(t, "type evidence impact")
            need(
                t["type"] in ("duplicate", "conflict", "growth"),
                "version count cannot trigger rewrite",
            )
            if t["type"] == "growth":
                fields(t, "behavior_delta")
                need(t["before"] > 0 and t["after"] > t["before"], "no measured growth")
            else:
                need(
                    isinstance(t["locations"], list) and len(set(t["locations"])) > 1,
                    "cite both locations",
                )
    return dict(
        template=select(r)[0] if mode == "first" else "preserve",
        skill=MODES[mode],
        project_policy=project_policy,
        policy_source=source,
        scope=r.get("scope", "local"),
        action=policy,
        facts_sha256=digest(r["facts"]),
        prerequisite="diagnose" if mode == "eval" else None,
    )


def inventory(folder):
    paths = sorted(folder.glob("*.json"))
    counts, cases, fails = Counter(), set(), []
    for path in paths:
        d = read(path)
        if not isinstance(d, dict) or not d.get("case_id"):
            continue
        fields(d, "items")
        cid = d["case_id"]
        need(cid not in cases, "duplicate case " + cid)
        cases.add(cid)
        local = Counter()
        for item in d["items"]:
            status = item["status"]
            local[status] += 1
            counts[status] += 1
            if status == "FAIL":
                fails.append(
                    dict(
                        id=cid + "/" + item["rule_id"],
                        file=str(path.resolve()),
                        sha256=digest(path),
                        reason=item.get("reason"),
                        source=d.get("source"),
                        native=d.get("native_judgment"),
                        excluded=d.get("evaluation_scope", {}).get(
                            "excluded_original_turn_ids"
                        ),
                    )
                )
        if "summary" in d:
            need(
                all(local[k] == v for k, v in d["summary"].items()),
                "summary mismatch " + cid,
            )
    need(cases, "no native cases, normalize the original data first")
    single(fails)
    return dict(cases=len(cases), counts=dict(counts), failures=fails)


def diagnose():
    inv, doc = read("inventory.json"), read("diagnosis.json")
    original = single(inv["failures"])
    need(inv["counts"].get("FAIL", 0) == len(original), "FAIL count mismatch")
    rows = single(doc["reviews"])
    need(
        original.keys() <= rows.keys(),
        "unreviewed failures: " + str(original.keys() - rows.keys()),
    )
    for k, item in original.items():
        need(digest(item["file"]) == item["sha256"], "source changed: " + k)
    for row in rows.values():
        fields(row, "trigger actual facts feedback action wording verdict reason")
        need(
            row["verdict"] in ("valid", "partial", "disputed", "unknown", "covered"),
            "invalid verdict",
        )
    groups = single(doc["issues"])
    touched, apply = set(), set()
    for key, g in groups.items():
        fields(g, "summary members cause disposition")
        need(
            g["disposition"]
            in ("apply", "evaluator", "simulation", "runtime", "hold", "covered"),
            "bad disposition",
        )
        need(set(g["members"]) <= rows.keys(), "unknown issue member")
        touched.update(g["members"])
        if g["disposition"] == "apply":
            fields(g, "location change expected control")
            need(
                all(rows[i]["verdict"] in ("valid", "partial") for i in g["members"]),
                "unsupported edit",
            )
            apply.add(key)
    need(touched == rows.keys(), "missing dispositions")
    return sorted(apply)


def headings(text):
    return [m[1].rstrip() for m in re.finditer(r"^#[ \t]+(.+)$", text, re.M)]


def variables(text):
    return set(re.findall(r"{{\s*([^{}\s]+)\s*}}", text))


def cases():
    data = read("cases.json")
    need(single(data), "empty suite")
    for c in data:
        fields(c, "id source kind messages expected")
        need(
            c["kind"] in ("target", "control") and c["messages"][-1]["role"] == "user",
            "bad trigger",
        )
        for msg in c["messages"]:
            fields(msg, "content role")
            need(msg["role"] in ("user", "assistant"), "bad message role")
    return data


def inputs(r):
    mode = r["mode"]
    need(route(r)["action"] == "allow", "diagnosis or impact review only")
    files = ["request.json", r["facts"], "cases.json"]
    suite = cases()
    sources = {c["source"] for c in suite}
    if mode != "first":
        files += ["baseline.md"]
        base = Path("baseline.md").read_text()
        need(base.strip(), "empty parent")
    if mode in ("eval", "facts"):
        files += ["facts-review.json", "evidence.md"]
        if mode == "eval":
            files += ["inventory.json", "diagnosis.json"]
            need(set(diagnose()) == sources, "case sources must match approved issues")
        if mode == "facts":
            need(len(set(r["refs"])) >= 2, "need previous and current facts")
        files.extend(ref[5:] for ref in r["refs"] if ref.startswith("file:"))
        from facts_review import load_review

        docs, decisions = load_review(
            r["repo"], r["refs"], "facts-review.json", sources
        )
        need(docs[-1]["sha256"] == digest(r["facts"]), "current facts differ from Git")
        need(
            {k for k, v in decisions.items() if v["decision"] == "apply"} == sources,
            "review coverage",
        )
        evidence = Path("evidence.md").read_text()
        for s in sources:
            need(s in evidence, "missing evidence for " + s)
            need(
                {c["kind"] for c in suite if c["source"] == s} == {"target", "control"},
                "missing control " + s,
            )
    else:
        files += ["behaviors.json"]
        behaviors = single(read("behaviors.json"))
        need(sources == behaviors.keys(), "missing or unknown behavior tests")
        for k, b in behaviors.items():
            fields(b, "trigger action boundary ref")
            need(
                any(c["source"] == k and c["kind"] == "target" for c in suite),
                "missing target " + k,
            )
            if mode == "reframe":
                fields(b, "old")
                need(b["old"] in base, "missing parent quote " + k)
                need(
                    any(c["source"] == k and c["kind"] == "control" for c in suite),
                    "missing control " + k,
                )
        if mode == "first":
            if Path("replay.json").exists():
                files.append("replay.json")
            fields(r, "map framework style headings")
            from authoring import select

            name, template = select(r)
            if name != "custom":
                need(
                    digest(r["framework"]) == digest(template),
                    "framework differs from selected template",
                )
                need(
                    headings(template.read_text())[1 if name == "general" else 0 :]
                    == r["headings"],
                    "use selected headings",
                )
            need(isinstance(r.get("variables"), list), "declare variables, [] if none")
            files += [r["map"], r["framework"], r["style"]]
            files.extend(r.get("materials", {}).values())
            for f in files:
                need(Path(f).read_text().strip(), "empty input " + f)
        else:
            fields(r, "regression_ids")
            need(
                set(r["regression_ids"]) <= single(suite).keys(),
                "historical cases missing",
            )
            if "headings" in r:
                fields(r, "framework_authorization")
    if mode != "first":
        for c in suite:
            need(
                variables(base) <= c.get("variables", {}).keys(),
                "missing parent variables",
            )
    return {f: digest(f) for f in files}


def check(r, path):
    text = Path(path).read_text()
    need(text.strip(), "empty candidate")
    mode = r["mode"]
    if mode == "first":
        expected, tokens = r["headings"], set(r["variables"])
    else:
        base = Path("baseline.md").read_text()
        expected, tokens = headings(base), variables(base)
        if mode == "reframe" and "headings" in r:
            expected = r["headings"]
        need(text != base, "unchanged")
    need(headings(text) == expected, "level-one headings changed")
    need(variables(text) == tokens, "variable mismatch")
    for sentence in r.get("locked", []):
        need(sentence in text, "required phrase missing")
    for c in cases():
        need(tokens <= c.get("variables", {}).keys(), "missing variables " + c["id"])
    if mode in ("first", "reframe"):
        mapping = read("mapping.json")
        need(
            single(read("behaviors.json")).keys() == mapping.keys(),
            "missing behavior mapping",
        )
        for key, quote in mapping.items():
            need(quote.strip() and quote in text, "missing candidate evidence " + key)
    result = dict(structure="ok", sha256=digest(path), characters=len(text))
    if mode == "first":
        from authoring import check_draft

        need(
            r.get("writing_mode", "single") in ("single", "dual"),
            "unknown writing_mode",
        )
        if r.get("writing_mode") == "dual":
            sys.path.insert(0, str(ENGINE.parents[1] / "the-first-prompt/scripts"))
            from first_prompt import merge

            need(merge() == read("merge.json"), "stale merge record")
        result["authoring"] = check_draft(r, text)
        export = Path("candidate.json")
        if not export.exists():
            save(export, dict(content=text))
        need(
            read(export) == dict(content=text),
            "previous export differs, use a new candidate directory",
        )
    return result


def verify(out, r):
    result = read(out / "result.json")
    need(result["mode"] == r["mode"] and result["session_id"], "wrong ReAPO run")
    need(
        result["parent_sha256"] == digest("baseline.md")
        and result["evidence_sha256"] == digest("evidence.md"),
        "input mismatch",
    )
    need(
        result["facts_documents"][-1]["sha256"] == digest(r["facts"]), "facts mismatch"
    )
    metadata = read(out / "reapo/run_metadata.json")
    need(
        metadata["session_id"] == result["session_id"]
        and metadata["status"] == "completed",
        "invalid ReAPO metadata",
    )
    need(
        read(out / "facts-review.json")["decisions"] == read("facts-review.json"),
        "facts decisions mismatch",
    )
    if result["status"] == "no_change":
        return dict(status="no_change", reason=result["reason"])
    info = check(r, out / "candidate.md")
    test = read(out / "quick-test.json")
    suite = single(cases())
    need(test["status"] == "pass" and result["status"] == "candidate", "not passed")
    need(
        info["sha256"] == result["candidate_sha256"] == test["candidate_sha256"]
        and test["parent_sha256"] == result["parent_sha256"],
        "hash mismatch",
    )
    need(
        single(test["cases"])
        == {k: dict({"variables": {}}, **v) for k, v in suite.items()},
        "test set mismatch",
    )
    sources = {c["source"] for c in suite.values()}
    need(
        {e["source"] for e in result["edits"]} == sources,
        "review omitted or unexpected edits",
    )
    keys, reproduced = set(), set()
    for row in test["rows"]:
        c = suite[row["id"]]
        key = row["id"], row["version"]
        need(
            key not in keys
            and all(row[k] == c[k] for k in ("messages", "source", "kind", "expected")),
            "replay mismatch",
        )
        keys.add(key)
        if row["version"] == "candidate":
            need(row["status"] == "PASS", "candidate failure or unknown")
        elif c["kind"] == "target" and row["status"] == "FAIL":
            reproduced.add(c["source"])
    need(
        keys == {(k, v) for k in suite for v in ("parent", "candidate")}
        and reproduced == sources,
        "incomplete test or not reproduced",
    )
    return dict(info, status="local_pass", cases=len(suite))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "command",
        choices="route inventory diagnose freeze check rewrite verify test".split(),
    )
    p.add_argument("--run", type=Path)
    p.add_argument("--out", type=Path, default=Path("rc1"))
    p.add_argument("--profile", type=Path)
    a = p.parse_args()
    cmd = a.command
    if cmd == "inventory":
        need(a.run and a.run.is_dir(), "specify --run")
        data = inventory(a.run)
        save("inventory.json", data)
        return dict(cases=data["cases"], counts=data["counts"])
    r = read("request.json")
    plan = route(r)
    if cmd == "route":
        return plan
    if cmd == "diagnose":
        approved = diagnose()
        return dict(
            plan,
            applicable=approved if plan["action"] == "allow" else [],
            reviewed=len(read("diagnosis.json")["reviews"]),
        )
    lock = inputs(r)
    if cmd == "freeze":
        need(
            not Path("candidate.md").exists() and not a.out.exists(),
            "freeze before generation",
        )
        save("frozen.json", lock)
        return dict(frozen=len(cases()))
    need(lock == read("frozen.json"), "frozen inputs changed")
    if cmd in ("check", "test"):
        need(r["mode"] in ("first", "reframe"), "use verify for ReAPO")
        info = check(r, "candidate.md")
        if cmd == "check":
            return info
        need(a.profile and a.profile.is_file(), "supply --profile")
        from suite import evaluate

        return evaluate(r, a.profile, a.out, lock)
    need(r["mode"] in ("eval", "facts"), "use check/test for whole drafts")
    if cmd == "rewrite":
        need(a.profile and a.profile.is_file(), "supply --profile")
        from quick_test import runtime

        runtime(a.profile)
        args = [
            sys.executable,
            str(ENGINE / "rewrite.py"),
            r["mode"],
            "--repo",
            r["repo"],
            "--baseline",
            "baseline.md",
            "--evidence",
            "evidence.md",
            "--facts-review",
            "facts-review.json",
            "--cases",
            "cases.json",
            "--profile",
            str(a.profile),
            "--out",
            str(a.out),
        ]
        for ref in r["refs"]:
            args.extend(["--facts", ref])
        rc = subprocess.run(args).returncode
        if rc:
            raise SystemExit(rc)
        need(inputs(r) == lock, "inputs changed during run")
    return verify(a.out, r)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        print(json.dumps(main(), ensure_ascii=False))
    except (ValueError, KeyError, OSError, TypeError, IndexError) as exc:
        sys.exit("Optimizer: " + str(exc))
