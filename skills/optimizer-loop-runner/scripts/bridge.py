"""Host file exchange or explicitly selected Codex CLI. Never invokes a shell."""

import hashlib
import json
import os
import random
import subprocess
import tempfile
import sys
from contextlib import contextmanager
from pathlib import Path


def backend():
    value = os.environ.get("CONVOAI_BACKEND", "host")
    if value not in ("codex", "host"):
        raise ValueError("CONVOAI_BACKEND must be host or codex")
    return value


def fingerprint(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


class Pending(Exception):
    pass


class Session:
    def __init__(self):
        self.index = 0
        self.folder = None

    def step(self, kind, data):
        self.index += 1
        path = self.folder / f"{self.index:03}-{kind}"
        signature = fingerprint(data)
        proof = path.with_suffix(".sha256")
        if proof.exists() and proof.read_text() != signature:
            raise ValueError("Inputs changed during host exchange. Use a fresh --out.")
        proof.write_text(signature)
        return path


session = Session()


@contextmanager
def workspace(out):
    if out.exists():
        raise FileExistsError(out)
    if backend() == "codex":
        yield out
        return
    # Keep API replies across resumptions. Rebuild reports from validated inputs.
    session.folder = out.with_name(out.name + ".exchange")
    session.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    session.index = 0
    try:
        with tempfile.TemporaryDirectory(dir=out.parent) as temp:
            stage = Path(temp) / "report"
            try:
                yield stage
            except Pending:
                raise
            except BaseException:
                if stage.exists():
                    stage.rename(out)
                raise
            else:
                stage.rename(out)
    except Pending as exc:
        print(json.dumps(exc.args[0], ensure_ascii=False))
        sys.exit(42)


def complete(role, prompt, schema=None, model=None):
    if backend() == "host":
        data = dict(role=role, prompt=prompt, schema=schema)
        path = session.step(role, data)
        request = path.with_suffix(".request.json")
        response = path.with_suffix(".response.json")
        if not request.exists():
            request.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        if json.loads(request.read_text()) != data:
            raise ValueError("Changed host request")
        if not response.is_file():
            raise Pending(
                dict(
                    status="awaiting_host",
                    role=role,
                    request=str(request),
                    response=str(response),
                )
            )
        return json.loads(response.read_text())
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "result.json"
        cmd = [
            "codex",
            "exec",
            "--ephemeral",
            "--skip-git-repo-check",
            "-s",
            "read-only",
            "-C",
            tmp,
        ]
        if model:
            cmd += ["-m", model]
        if schema:
            spec = Path(tmp) / "schema.json"
            spec.write_text(json.dumps(schema))
            cmd += ["--output-schema", str(spec)]
        subprocess.run(
            cmd + ["-o", str(output), "-"],
            input=prompt,
            text=True,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=600,
        )
        raw = output.read_text().strip()
        if raw.startswith("```"):
            raw = "\n".join(raw.splitlines()[1:-1])
        return json.loads(raw)


def answer_rows(inputs, build):
    if backend() == "codex":
        rows = build()
        random.SystemRandom().shuffle(rows)
        return rows
    path = session.step("seat", inputs).with_suffix(".private.json")
    if not path.exists():
        rows = build()
        random.SystemRandom().shuffle(rows)
        path.write_text(json.dumps(rows, ensure_ascii=False))
    return json.loads(path.read_text())
