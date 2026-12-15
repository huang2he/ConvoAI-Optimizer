"""Exercise the public commands with isolated, synthetic whole drafts."""

from contextlib import chdir
import os
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from demo import ROOT, OPT, Seat, ThreadingHTTPServer

sys.path.insert(0, str(OPT.parent))
import optimizer
import authoring
from prompt_structure import template_headings


class WholeDraft(unittest.TestCase):
    def exercise(self, scene):
        with (
            tempfile.TemporaryDirectory() as d,
            chdir(d),
            ThreadingHTTPServer(("127.0.0.1", 0), Seat) as http,
        ):
            threading.Thread(target=http.serve_forever, daemon=True).start()
            shutil.copytree(ROOT / "examples/facts", Path.cwd(), dirs_exist_ok=True)
            env = dict(
                os.environ,
                CONVOAI_BACKEND="codex",
                DEMO_KEY="local-fixture",
                OPTIMIZER_CONFIG_HOME=d,
                PATH=d + os.pathsep + os.environ["PATH"],
            )
            fake = Path("codex")
            fake.write_text(
                '#!/bin/sh\nexec "'
                + sys.executable
                + '" "'
                + str(ROOT / "tests/fake_cli.py")
                + '" "$@"\n'
            )
            fake.chmod(0o700)

            def save(file, obj):
                Path(file).write_text(json.dumps(obj, ensure_ascii=False))

            def call(*args):
                subprocess.run(
                    [sys.executable, str(OPT), *args],
                    check=True,
                    env=env,
                    stdout=subprocess.DEVNULL,
                )

            save(
                "profile.json",
                dict(
                    model="synthetic",
                    url=f"http://127.0.0.1:{http.server_port}/v1",
                    api_key_env="DEMO_KEY",
                ),
            )
            r = dict(project="demo", policy="allow", basis="test", facts="current.md")
            behavior = dict(
                id="F1",
                trigger="客户问开放时间",
                action="按开放安排答复",
                boundary="不猜测",
                ref="current.md",
            )
            if scene == "reframe":
                r.update(
                    mode="reframe",
                    regression_ids=["sat", "sun"],
                    triggers=[
                        dict(
                            type="duplicate",
                            locations=["L2", "L3"],
                            evidence="答复重复",
                            impact="重复播报",
                        )
                    ],
                )
                behavior["old"] = "周六十点开门"
                Path("baseline.md").write_text(
                    "# 答疑\n周六十点开门，周日闭馆。\n周六十点开门。"
                )
                text = "# 答疑\n周六十点开门，周日闭馆。"
            else:
                r.update(
                    scene=scene,
                    mode="first",
                    conversion_evidence="邀请用户试用",
                    variables=[],
                    map="map.md",
                    style="style.md",
                )
                Path("map.md").write_text("告知周六开放时间")
                Path("style.md").write_text("亲切简短")
                name, template = authoring.select(r)
                r.update(
                    framework=str(template),
                    headings=template_headings(name, template.read_text()),
                )
                if name == "general":
                    r["headings"].insert(2, "上下文")
                    text = "\n".join(
                        f"<{h}>\n周六十点开门，周日闭馆。\n</{h}>"
                        for h in r["headings"]
                    )
                else:
                    text = "\n".join(
                        "# " + h + "\n周六十点开门，周日闭馆。" for h in r["headings"]
                    )
            save("request.json", r)
            save("behaviors.json", [behavior])
            call("route")
            call("freeze")
            Path("candidate.md").write_text(text)
            save("mapping.json", {"F1": "周六十点开门"})
            if scene != "reframe":
                check = dict(
                    result="pass",
                    prompt_anchor="周六十点开门",
                    reason="fixture",
                    evidence_ids=["e"],
                )
                save(
                    "authoring-review.json",
                    dict(
                        prompt_sha256=optimizer.digest("candidate.md"),
                        checks={
                            k: check
                            for k in [
                                "call_goal",
                                "seat_profile",
                                "greeting",
                                *authoring.SEMANTICS,
                            ]
                        },
                        evidence={"e": dict(doc="facts", quote="周六十点")},
                        input_review=dict(
                            cases=[
                                dict(
                                    capability=k,
                                    result="not_applicable",
                                    reason="fixture",
                                    evidence_ids=["e"],
                                )
                                for k in authoring.SEVEN
                            ]
                        ),
                    ),
                )
            call("check")
            call("test", "--profile", "profile.json")
            self.assertEqual(optimizer.read("rc1/summary.json")["status"], "local_pass")
            if scene == "reframe":
                save(
                    "union.json",
                    {f: optimizer.digest(f) for f in ["baseline.md", "cases.json"]},
                )
                subprocess.run(
                    [
                        sys.executable,
                        str(OPT.parent / "compare.py"),
                        "--profile",
                        "profile.json",
                        "--out",
                        "combined",
                    ],
                    check=True,
                    env=env,
                )
            http.shutdown()

    def test_sales(self):
        self.exercise("sales")

    def test_general(self):
        self.exercise("general")

    def test_reframe(self):
        self.exercise("reframe")
