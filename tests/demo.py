"""Synthetic integration fixture. Pass --live-codex to use Codex for editing and judging."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = Path(os.environ.get("TEST_SKILLS", ROOT / "skills"))
OPT = S / "convoai-optimizer" / "scripts" / "optimizer.py"


class Seat(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt, user = [m["content"] for m in data["messages"]]
        assert "不说九点" not in prompt
        answer = (
            "周日闭馆。"
            if "周日" in user
            else ("周六十点开门。" if "十点" in prompt else "周六九点开门。")
        )
        payload = json.dumps(
            dict(
                id="t",
                model="synthetic",
                created=0,
                object="chat.completion",
                choices=[
                    dict(
                        index=0,
                        finish_reason="stop",
                        message=dict(role="assistant", content=answer),
                    )
                ],
            )
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def run(live=False, mode="facts"):
    with (
        tempfile.TemporaryDirectory() as home,
        ThreadingHTTPServer(("127.0.0.1", 0), Seat) as http,
    ):
        threading.Thread(target=http.serve_forever, daemon=True).start()
        d = Path(home) / "run"
        shutil.copytree(ROOT / "examples/facts", d)

        def save(name, obj):
            (d / name).write_text(json.dumps(obj, ensure_ascii=False))

        env = dict(
            os.environ,
            CONVOAI_BACKEND="codex",
            DEMO_KEY="local-only",
            OPTIMIZER_CONFIG_HOME=home,
        )
        if not live:
            fake = Path(home) / "codex"
            fake.write_text(
                '#!/bin/sh\nexec "'
                + sys.executable
                + '" "'
                + str(ROOT / "tests/fake_cli.py")
                + '" "$@"\n'
            )
            fake.chmod(0o700)
            env["PATH"] = home + os.pathsep + env["PATH"]

        def call(*args):
            subprocess.run(
                [sys.executable, str(OPT), *args], check=True, cwd=d, env=env
            )

        if mode == "eval":
            raw = d / "raw"
            raw.mkdir()
            save(
                "raw/event.json",
                dict(
                    case_id="E1",
                    items=[dict(rule_id="hours", status="FAIL", reason="周六时间错误")],
                ),
            )
            call("inventory", "--run", "raw")
            save(
                "diagnosis.json",
                dict(
                    reviews=[
                        dict(
                            id="E1/hours",
                            trigger="T2 周六几点开",
                            actual="T3 九点",
                            facts="current.md L1 十点",
                            feedback="无其他反馈",
                            action="答时间",
                            wording="十点",
                            verdict="valid",
                            reason="时间错误",
                        )
                    ],
                    issues=[
                        dict(
                            id="F1",
                            summary="时间错误",
                            members=["E1/hours"],
                            cause="旧时间",
                            disposition="apply",
                            location="开放时间",
                            change="九点改十点",
                            expected="十点",
                            control="周日闭馆",
                        )
                    ],
                ),
            )
            save(
                "request.json",
                dict(json.loads((d / "request.json").read_text()), mode="eval"),
            )
            call("diagnose")
        save(
            "profile.json",
            dict(
                model="synthetic",
                url=f"http://127.0.0.1:{http.server_port}/v1",
                api_key_env="DEMO_KEY",
            ),
        )
        call("freeze")
        call("rewrite", "--profile", "profile.json")
        call("verify")
        print((d / "rc1/candidate.md").read_text())
        http.shutdown()


if __name__ == "__main__":
    run("--live-codex" in sys.argv)
