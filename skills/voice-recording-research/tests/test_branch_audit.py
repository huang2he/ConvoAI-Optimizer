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
from turn_review import signal, turn_windows, logical_groups, WEIGHTS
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
            ("客户", "我找到了。"),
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

    def choose(self, **fields):
        review = copy.deepcopy(self.review)
        review["branches"][0]["candidates"][1].update(fields)
        return a.select(self.cfg, self.rows, review)

    def test_verified_and_pending_do_not_compete(self):
        b, d = self.choose()
        self.assertEqual(d[0]["decision"], "document_pending")
        self.assertIsNone(d[0]["score"])
        self.assertEqual(len(b[0]["choices"]), 1)
        path = self.root / "sample.xmind"
        a.export_map(path, "测试", b, self.rep | {"selected": 1})
        self.assertGreater(validate_map(path), 10)
        with ZipFile(path) as z:
            content = z.read("content.json").decode()
            self.assertIn("待实测", content)
            self.assertIn("点开记录就能看到进度。", content)
            self.assertNotIn("13800000000", content)

    def test_recall_before_review(self):
        self.live["candidates"] = []
        out = a.recall(self.cfg, self.rows, self.review, self.root, {})
        self.assertGreater(out["A1"]["matched"], 0)
        self.assertEqual(out["A1"]["matched"], out["A1"]["unreviewed"])
        b, _ = a.select(self.cfg, self.rows, self.review, out)
        self.assertIn("尚未审阅", b[0]["reason"])
        self.assertTrue((self.root / "unmatched.json").exists())

    def test_attitude_and_result(self):
        self.rows["demo:m0003"]["text"] = "没有，我这边只有三个点。"
        b, d = self.choose(
            attitude="neutral", completion="done", feedback_reason="客户报告了真实页面"
        )
        self.assertEqual(d[1]["decision"], "selected")
        self.assertLess(d[1]["score"], 100)
        self.assertIn("clarify_negation", self.choose()[1][1]["decision"])
        self.rows["demo:m0003"]["text"] = "我五十三岁。"
        _, d = self.choose(
            attitude="neutral", completion="done", business_result="ineligible"
        )
        self.assertEqual(d[1]["breakdown"]["completion"], 5)
        self.assertEqual(
            d[1]["score"],
            self.choose(
                attitude="neutral", completion="done", business_result="eligible"
            )[1][1]["score"],
        )
        self.assertEqual(sum(WEIGHTS.values()), 100)

    def test_negative_and_weak(self):
        for reply in ["不用了，别再打了", "嗯。", "我知道，但我不要了。", ""]:
            self.rows["demo:m0003"]["text"] = reply
            self.assertIsNone(self.choose()[1][1]["score"])
        self.assertNotEqual(signal("哦，不要钱啊。"), "refusal_risk")
        self.assertNotEqual(signal("没有，我只看到三个点。"), "refusal_risk")

    def test_roles_and_pauses(self):
        self.rows["demo:m0005"]["source"] = {"end_seconds": 3}
        self.rows["demo:m0006"]["source"] = {"start_seconds": 8}
        groups = logical_groups(self.rows, {})
        self.assertIn("pause", [x["boundary"] for x in groups])
        self.assertNotIn(
            "pause",
            [x["boundary"] for x in logical_groups(self.rows, {"turn_gap_seconds": 8})],
        )
        self.assertIn(
            "reviewed_break",
            [
                x["boundary"]
                for x in logical_groups(
                    self.rows, {"turn_breaks": {"demo:m0006": "重新开口"}}
                )
            ],
        )
        windows = list(turn_windows(self.rows))
        self.assertFalse(windows[-1]["feedback_sids"])
        self.assertFalse(windows[-1]["previous_sids"])

    def test_rule_and_privacy(self):
        for s, reason in [
            ("当天办好", "R1"),
            ("[object Object]", "damaged"),
            ("电话13800000000", "sensitive"),
        ]:
            self.rows["demo:m0002"]["text"] = s
            self.assertIn(reason, self.choose()[1][1]["decision"])

    def test_document_only_and_mismatch(self):
        self.cfg["documents"][0]["kind"] = "rule"
        self.assertIn("rule_or_unclassified", self.choose()[1][0]["decision"])
        self.cfg["documents"][0]["kind"] = "spoken"
        self.live["candidates"][0].update(evidence_turn="demo:m0002")
        self.assertIn("different_wording", self.choose()[1][0]["decision"])

    def test_vetoes(self):
        for patch in [
            dict(turn_sids=[]),
            dict(feedback_sid="demo:m0001"),
            dict(naturalness=2),
            dict(context=1),
            dict(coherent=False),
            dict(attitude="negative"),
            dict(rationale=""),
        ]:
            self.assertIsNone(self.choose(**patch)[1][1]["score"])

    def test_cross_call_and_top_three(self):
        candidates = []
        rows = {}
        for i, line in enumerate(
            [
                "点开记录就能看到进度。",
                "点开记录就能看到进度。",
                "点一下申请记录就行了。",
                "您在记录页查看就行了。",
                "打开进度查询就可以看。",
            ]
        ):
            for j in range(1, 4):
                item = copy.deepcopy(self.rows[f"demo:m000{j}"])
                item.update(conversation_id=str(i), sid=f"{i}-{j}")
                if j == 2:
                    item["text"] = line
                rows[item["sid"]] = item
            candidates.append(
                dict(
                    self.live["candidates"][1],
                    sid=f"{i}-2",
                    turn_sids=[f"{i}-2"],
                    feedback_sid=f"{i}-3",
                )
            )
        self.live["candidates"] = candidates
        self.live["evidence"] = ["0-1"]
        b, d = a.select(self.cfg, rows, copy.deepcopy(self.review))
        self.assertEqual(len(b[0]["choices"]), 3)
        self.assertEqual(d[0]["usage_calls"], 2)
        self.assertEqual([x["decision"] for x in d].count("duplicate"), 1)
        self.assertEqual(d[-1]["decision"], "beyond_top3")
        rows["1-3"]["text"] = "别再打了"
        b, d = a.select(self.cfg, rows, copy.deepcopy(self.review))
        self.assertIn("mixed_results", d[0]["decision"])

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

    def test_join_boundaries(self):
        cfg = {
            "turn_gap_seconds": 1,
            "turn_joins": {"demo:m0006": "经过来源复核，停顿后续说同一句"},
        }
        self.rows["demo:m0005"].update(end_seconds=4)
        self.rows["demo:m0006"].update(start_seconds=9)
        self.assertIn("demo:m0006", list(turn_windows(self.rows, cfg))[1]["turn_sids"])
        with self.assertRaises(ValueError):
            logical_groups(self.rows, {"turn_joins": {"demo:m0002": "无效"}})

    def test_no_cherry_picking(self):
        self.rows["demo:m0003"].update(end_seconds=4)
        self.rows["demo:m0004"].update(start_seconds=9, role="user", text="不要了。")
        self.assertIn("refusal_risk", self.choose()[1][1]["decision"])

    def test_verified_document_with_real_evidence(self):
        self.cfg["documents"][0]["text"] = self.rows["demo:m0002"]["text"]
        original = self.live["candidates"][1].copy()
        original["evidence_turn"] = original.pop("sid")
        self.live["candidates"][0].update(original)
        b, d = self.choose()
        self.assertEqual(b[0]["choices"][0]["kind"], "业务原文")
        self.assertEqual(d[1]["decision"], "duplicate")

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
