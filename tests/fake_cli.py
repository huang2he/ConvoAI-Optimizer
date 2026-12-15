"""Stand-in for Codex CLI only in offline tests."""

import json
import sys
from pathlib import Path

raw = sys.stdin.read()
if "--output-schema" in sys.argv:
    batch = json.loads(raw.splitlines()[-1])
    out = dict(
        verdicts=[
            dict(
                key=row["key"],
                status="FAIL" if "九点" in row["reply"] else "PASS",
                reason=row["reply"],
            )
            for row in batch
        ]
    )
else:
    assert "F1" in raw and "submit_candidate" in raw
    out = {
        "calls": [
            {
                "name": "submit_candidate",
                "args": {
                    "edits": [{"source": "F1", "old": "周六九点", "new": "周六十点"}]
                },
            }
        ]
    }
Path(sys.argv[sys.argv.index("-o") + 1]).write_text(json.dumps(out))
