import os
import json
import sys
import subprocess
import tempfile
import shutil
import threading
import unittest
from contextlib import chdir
from pathlib import Path
from demo import ROOT, S, OPT, Seat, ThreadingHTTPServer

sys.path.insert(0, str(OPT.parent))
sys.path.insert(0, str(S / "the-first-prompt/scripts"))
import replay
import first_prompt
import validate_handoff


class Host(unittest.TestCase):
    def test_no_codex(self):
        class Count(Seat):
            calls = 0

            def do_POST(self):
                Count.calls += 1
                super().do_POST()

        with (
            tempfile.TemporaryDirectory() as home,
            ThreadingHTTPServer(("127.0.0.1", 0), Count) as http,
        ):
            threading.Thread(target=http.serve_forever, daemon=True).start()
            d = Path(home) / "run"
            shutil.copytree(ROOT / "examples/facts", d)
            env = dict(
                os.environ, PATH=home, DEMO_KEY="demo", OPTIMIZER_CONFIG_HOME=home
            )
            env.pop("CONVOAI_BACKEND", None)
            (d / "profile.json").write_text(
                json.dumps(
                    dict(
                        model="synthetic",
                        url=f"http://127.0.0.1:{http.server_port}/v1",
                        api_key_env="DEMO_KEY",
                    )
                )
            )

            def call(*args):
                return subprocess.run(
                    [sys.executable, str(OPT), *args],
                    env=env,
                    cwd=d,
                    text=True,
                    capture_output=True,
                )

            self.assertEqual(call("freeze").returncode, 0)
            for step in ["edit", "judge", "finish"]:
                res = call("rewrite", "--profile", "profile.json")
                if step == "finish":
                    self.assertEqual(res.returncode, 0, res.stderr)
                    break
                self.assertEqual(res.returncode, 42, res.stderr)
                msg = json.loads(res.stdout)
                self.assertEqual(msg["role"], step)
                data = json.loads((d / msg["request"]).read_text())
                if step == "edit":
                    response = dict(
                        calls=[
                            dict(
                                name="submit_candidate",
                                args=dict(
                                    edits=[
                                        dict(
                                            old="周六九点", new="周六十点", source="F1"
                                        )
                                    ]
                                ),
                            )
                        ]
                    )
                else:
                    blind = json.loads(data["prompt"].splitlines()[-1])
                    self.assertTrue(all("version" not in x for x in blind))
                    response = dict(
                        verdicts=[
                            dict(
                                key=x["key"],
                                status="FAIL" if "九点" in x["reply"] else "PASS",
                                reason=x["reply"],
                            )
                            for x in blind
                        ]
                    )
                (d / msg["response"]).write_text(json.dumps(response))
            self.assertEqual(Count.calls, 4)
            self.assertEqual(call("verify").returncode, 0)
            http.shutdown()

    def test_replay(self):
        history = [
            dict(role="user", content="什么时候开？"),
            dict(role="assistant", content="旧回复"),
            dict(role="user", content="周日呢？"),
        ]
        c = dict(
            id="1",
            messages=history,
            opening="",
            checks={"1": "时间", "3": "周日"},
            kind="call",
        )
        rows = list(
            replay.perform(
                [c, dict(c, kind="probe", expected="检查")],
                lambda c, h, m, i, j, e: dict(reply="新回复", history=h, mode=m),
            )
        )
        self.assertEqual(len(rows), 15)
        self.assertEqual(rows[1]["history"][1]["content"], "新回复")
        self.assertEqual(rows[7]["history"][1]["content"], "旧回复")
        self.assertEqual(rows[6]["history"], history[:1])

    def test_map(self):
        with tempfile.TemporaryDirectory() as d, chdir(d):
            text = (S / "the-first-prompt/references/map.md").read_text()
            examples = [block.split("```")[0] for block in text.split("```json")[1:]]
            for name, value in zip(["calls.json", "blueprint.json"], examples):
                Path(name).write_text(value)
            first_prompt.rank()
            first_prompt.build()
            self.assertTrue(Path("map.html").exists())
            data = first_prompt.read("blueprint.json")
            data["flow"][0]["cards"][0]["slots"]["时间"] = "八点"
            Path("blueprint.json").write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "mismatch"):
                first_prompt.build()

    def test_merge(self):
        with tempfile.TemporaryDirectory() as d, chdir(d):
            Path("frozen.json").write_text("{}")
            Path("request.json").write_text(
                '{"authors":["one","two"],"headings":["A"]}'
            )
            for name, body in [("host", "甲"), ("peer", "乙"), ("candidate", "丙")]:
                Path(name + ".md").write_text("# A\n" + body)
            Path("decisions.json").write_text(
                '[{"module":"A","take":"combine","reason":"测试","host_anchor":"甲","peer_anchor":"乙","final_anchor":"丙"}]'
            )
            self.assertEqual(len(first_prompt.merge()), 5)
            Path("peer.md").write_text("# A\n不同")
            with self.assertRaises(ValueError):
                first_prompt.merge()

    def test_handoff(self):
        row = dict(
            project="sample",
            mode="reframe",
            status="no_change",
            inputs=dict(facts="f", baseline="p", history="h"),
            outputs=dict(audit="a"),
            summary="ok",
            next="stop",
            gaps=[],
        )
        validate_handoff.validate(row)
        with self.assertRaises(ValueError):
            validate_handoff.validate(dict(row, mode="first", status="ready"))
