"""Compose a plan from the host's reading of the user's request. No model calls."""

import json
import sys
from pathlib import Path

FIRST, LOOP, FRAME = "the-first-prompt", "optimizer-loop-runner", "reframe-after-rounds"


def plan(task):
    flags = {
        "baseline",
        "facts_changed",
        "eval",
        "audit",
        "structure_problem",
        "first",
        "receipt",
    }
    for key in flags.intersection(task):
        if type(task[key]) is not bool:
            raise ValueError(f"{key} must be a JSON boolean")
    policy = task["policy"]
    if policy not in ("allow", "calibrate", "review"):
        raise ValueError("unknown policy")
    goals = task.get("goal_type", "unclear")
    if goals not in ("conversion", "service", "unclear"):
        raise ValueError("invalid goal_type")
    steps = []

    def add(skill, mode):
        steps.append(dict(skill=skill, mode=mode))

    if task.get("receipt"):
        add(LOOP, "reconcile")
    if task.get("first") and not task.get("baseline"):
        if goals == "conversion" and not task.get("goal_quote", "").strip():
            raise ValueError("quote the confirmed conversion goal")
        add(FIRST, "first" if policy == "allow" else "review")
    if task.get("facts_changed"):
        add(LOOP, "facts" if policy == "allow" and task.get("baseline") else "impact")
    if task.get("eval"):
        add(LOOP, "diagnose")
        if policy == "calibrate":
            add(LOOP, "calibrate")
        elif policy == "allow" and task.get("baseline"):
            add(LOOP, "eval_if_supported")
    if task.get("audit") or task.get("structure_problem"):
        add(FRAME, "audit")
        if task.get("baseline") and policy == "allow" and task.get("structure_problem"):
            add(FRAME, "reframe_if_supported")
    template = "preserve"
    if any(row["mode"] == "first" for row in steps):
        template = (
            "custom"
            if task.get("framework_authorization")
            else ("sales" if goals == "conversion" else "general")
        )
    return dict(
        steps=steps,
        template=template,
        needs_context=not steps,
        state="plan_only",
        publish=False,
    )


if __name__ == "__main__":
    print(json.dumps(plan(json.loads(Path(sys.argv[1]).read_text())), indent=2))
