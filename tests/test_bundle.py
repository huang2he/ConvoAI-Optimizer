import json
import sys
import unittest
import tempfile
import re
from pathlib import Path
from unittest.mock import patch
from demo import run, ROOT, S

sys.path.insert(0, str(S / "convoai-optimizer/scripts"))
import optimizer
import plan
import authoring
import quick_test


class Bundle(unittest.TestCase):
    def test_routes(self):
        for trial in json.loads((ROOT / "evals/evals.json").read_text()):
            decision = plan.plan(trial["task"])
            self.assertEqual([s["mode"] for s in decision["steps"]], trial["expected"])
            self.assertEqual(decision["template"], trial["template"])
            self.assertFalse(decision["publish"])

    def test_first_entry(self):
        entry = (S / plan.FIRST / "SKILL.md").read_text()
        instructions = entry + "".join(
            f.read_text() for f in (S / plan.FIRST / "playbooks").glob("*.md")
        )
        for name in (
            "voice-project",
            "voice-recording-research",
            "voice-business-grill",
            "voice-flow-design",
            "voice-wording-extraction",
            "voice-wording-map",
            "voice-prompt-authoring",
            "voice-prompt-release",
        ):
            self.assertIn(name, instructions)
        for goal, scene, key, label in [
            ("conversion", "sales", "sales", "销售模版"),
            ("service", "general", "general", "通用模版"),
            ("unclear", "unclear", "general", "通用模版"),
        ]:
            task = dict(
                policy="allow", first=True, goal_type=goal, goal_quote="试驾邀约"
            )
            result = plan.plan(task)
            chosen, path = authoring.select(
                dict(scene=scene, conversion_evidence=task["goal_quote"])
            )
            self.assertEqual(result["template"], key)
            self.assertEqual(chosen, key)
            self.assertEqual(path.name, key + ".md")
            self.assertIn(f"[{label}](assets/{path.name})", entry)

    def test_assets(self):
        for kind, sha in [
            (
                "sales",
                "3168a106385cc03f0ef11fc677e496ee33197829a17dae71e7a16dae07e7c9b5",
            ),
            (
                "general",
                "7e402d5497eb7fafc12f39a453aa73a29ebe1a814cfbf4206f5f6116e703f821",
            ),
        ]:
            _, file = authoring.select(dict(scene=kind, conversion_evidence="试驾邀约"))
            self.assertEqual(optimizer.digest(file), sha)
        with self.assertRaises(ValueError):
            authoring.select(dict(scene="sales"))

    def test_links(self):
        for skill in (plan.FIRST, plan.LOOP, plan.FRAME, "convoai-optimizer", "voice-recording-research"):
            for doc in (S / skill).rglob("*.md"):
                if ".venv" in doc.parts:
                    continue
                for dest in re.findall(r"\]\(([^)]+)\)", doc.read_text()):
                    if not dest.startswith(("http", "#")):
                        self.assertTrue((doc.parent / dest).exists(), str(doc) + dest)

    def test_skill_routes(self):
        # Every task-specific guide must be reachable from a skill entry.
        pending = [
            S / name / "SKILL.md"
            for name in (plan.FIRST, plan.LOOP, plan.FRAME, "convoai-optimizer", "voice-recording-research")
        ]
        visited = set()
        while pending:
            doc = pending.pop().resolve()
            if doc in visited:
                continue
            visited.add(doc)
            for link in re.findall(r"\]\(([^)]+)\)", doc.read_text()):
                if link.endswith(".md") and not link.startswith("http"):
                    pending.append(doc.parent / link)
        for guide in S.glob("*/playbooks/*.md"):
            self.assertIn(guide.resolve(), visited)
        for entry in S.glob("*/SKILL.md"):
            if entry.parent.name in (
                plan.FIRST,
                plan.LOOP,
                plan.FRAME,
                "convoai-optimizer",
            ):
                self.assertNotIn("```json", entry.read_text())

    def test_reframe(self):
        with tempfile.TemporaryDirectory() as d:
            facts = Path(d) / "facts"
            facts.write_text("门店")
            req = dict(
                project="synthetic",
                mode="reframe",
                facts=str(facts),
                policy="allow",
                basis="test",
            )
            self.assertEqual(optimizer.route(req)["action"], "review")
            req.update(
                triggers=[
                    dict(
                        type="duplicate",
                        locations=["L1", "L3"],
                        evidence="same",
                        impact="twice",
                    )
                ]
            )
            self.assertEqual(optimizer.route(req)["action"], "allow")
            self.assertEqual(
                optimizer.route(dict(req, policy="calibrate"))["action"], "calibrate"
            )
            file = Path(d) / "candidate.md"
            file.write_text("# A\n新稿")
            with patch.object(
                optimizer.Path, "read_text", side_effect=["# A\n新稿", "# B\n父稿"]
            ):
                with self.assertRaisesRegex(ValueError, "headings"):
                    optimizer.check(req, file)

    def test_control_required(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "c.json"
            path.write_text(
                json.dumps(
                    json.loads((ROOT / "examples/facts/cases.json").read_text())[:1]
                )
            )
            with self.assertRaisesRegex(ValueError, "control"):
                quick_test.load_cases(path)

    def test_facts(self):
        run()

    def test_eval(self):
        run(mode="eval")
