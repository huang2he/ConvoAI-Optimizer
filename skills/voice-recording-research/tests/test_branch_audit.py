"""Isolated, synthetic tests. No model load, network or project modification."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

S = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S / "scripts"))
import branch_audit as a
from branch_xmind import validate_map


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cfg = json.loads((S / "assets/branch-audit.example.json").read_bytes())
        self.review = json.loads((S / "assets/branch-review.example.json").read_bytes())
        self.rows = {}
        self.folder = self.root / "analysis/t1/clustering"
        self.folder.mkdir(parents=True)
        messages = [
            ("客户", "进度？"),
            ("销售", "点开记录就能看到进度。"),
            ("客户", "没看到"),
            ("未知", "未知声音"),
            ("销售", "一定通过。"),
            ("销售", "[object Object]"),
            ("销售", "联系13800000000。"),
            ("销售", "点开记录就能看到进度！"),
            ("销售", "这里可以查进度。"),
            ("销售", "进入进度页查询。"),
            ("客户", ""),
            ("客户", "谢谢。"),
        ]
        data = dict(
            conversations=[
                dict(
                    conversation_id="demo",
                    messages=[dict(role=r, content=t) for r, t in messages],
                )
            ]
        )
        raw = json.dumps(data).encode()
        (self.folder / "source-conversations.json").write_bytes(raw)
        _, seg, ex = a.build_segments(data)
        a.write_json(
            self.folder / "run_manifest.json",
            dict(
                run_id="t1",
                conversations_sha256=hashlib.sha256(raw).hexdigest(),
                parameters={"context_chars": 120},
                truncated_unit_ids=[],
            ),
        )
        a.write_jsonl(self.folder / "segments.jsonl", seg)
        a.write_json(self.folder / "excluded-messages.json", ex)
        a.write_jsonl(
            self.folder / "raw_clusters.jsonl",
            [
                dict(
                    segment_ids=[s["sid"]],
                    unit_id=str(i),
                    cluster_key=s["role"] + ":-1",
                    role=s["role"],
                )
                for i, s in enumerate(seg)
            ],
        )
        self.rep, self.rows, self.chains, _ = a.scan(self.root, "t1", self.cfg)
        self.live = self.review["branches"][0]

    def test_full_scan(self):
        self.assertEqual(self.rep["segments"], 11)
        self.assertEqual(self.rep["excluded"], 1)
        self.assertEqual(self.rep["flags"]["damaged"], 1)
        self.assertEqual(self.rep["flags"]["unknown"], 1)
        self.assertEqual(self.rep["flags"]["outlier"], 11)
        self.assertEqual(self.chains[0]["feedback"], ["demo:m0003"])
        self.assertEqual(self.chains[1]["response"], [])
        self.assertEqual(self.rep["topics"]["进度"]["calls"], 1)

    def test_candidates(self):
        for i in [5, 6, 7, 8, 9, 10]:
            self.live["candidates"].append(
                dict(sid=f"demo:m{i:04d}", when="测试", fit=4, clarity=3)
            )
        b, d = a.select(self.cfg, self.rows, self.review)
        self.assertEqual(len(b[0]["choices"]), 3)
        self.assertEqual(b[0]["choices"][0]["kind"], "业务原文")
        self.assertEqual(
            [m["decision"] for m in d[2:]],
            ["R1", "damaged", "sensitive", "duplicate", "selected", "beyond_top3"],
        )
        path = self.root / "test.xmind"
        a.export_map(path, "测试", b, self.rep | {"selected": 3})
        self.assertGreater(validate_map(path), 10)
        with ZipFile(path) as z:
            content = z.read("content.json").decode()
            self.assertNotIn("13800000000", content)
            self.assertIn("点开记录就能看到进度。", content)

    def test_expired(self):
        self.cfg["rules"][0]["status"] = "historical"
        b, _ = a.select(self.cfg, self.rows, self.review)
        self.assertEqual(b[0]["status"], "gap")
        self.assertFalse(b[0]["choices"])

    def test_invalid(self):
        for update in [{"sid": "demo:m0001"}, {"sid": "demo:m0004"}, {"text": "改写"}]:
            r = copy.deepcopy(self.review)
            r["branches"][0]["candidates"][1].update(update)
            with self.assertRaises(ValueError):
                a.select(self.cfg, self.rows, r)
        self.live["next"][0]["to"] = "none"
        with self.assertRaises(ValueError):
            a.select(self.cfg, self.rows, self.review)

    def test_corruption(self):
        (self.folder / "source-conversations.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            a.load_run(self.root, "t1")

    def test_ingest(self):
        raw = self.root / "raw"
        raw.mkdir()
        for i, turns in enumerate([[], [dict(text="内容", speaker="客户")]]):
            a.write_json(
                raw / f"{i}.json",
                dict(call_id=str(i), transcripts=dict(workbook_asr=turns)),
            )
        self.assertEqual(a.ingest(raw, self.root), dict(files=2, empty=1, rows=1))


if __name__ == "__main__":
    unittest.main()
