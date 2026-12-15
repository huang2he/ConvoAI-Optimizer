"""Regression tests for the six-block voice prompt format."""

from contextlib import chdir
import json, sys, tempfile, unittest
from pathlib import Path
from demo import OPT

sys.path.insert(0, str(OPT.parent))
import optimizer
import first_prompt
from prompt_structure import blocks, REQUIRED


def render(names=REQUIRED):
    return "\n".join(f"<{n}>\n## 内容\n{n}示例\n</{n}>" for n in names)


class General(unittest.TestCase):
    def test_order_and_optional(self):
        self.assertEqual(optimizer.headings(render()), list(REQUIRED))
        names = (*REQUIRED[:2], "产品信息", "示例", "上下文", *REQUIRED[2:])
        self.assertEqual(optimizer.headings(render(names)), list(names))
        self.assertEqual(
            optimizer.headings("# 角色与输出\n内容\n# 主干对话流程"),
            ["角色与输出", "主干对话流程"],
        )

    def test_reject_invalid_modules(self):
        for text in (
            render(REQUIRED[1:]),
            render()[0:-5],
            render().replace("</任务>", "</角色>"),
            render().replace("## 内容", "##### 内容"),
            render().replace("<任务>", "< 任务 >"),
            render().replace("<规则限制>", "<规则限制>\n<角色>"),
            render((*REQUIRED, "示例")),
            render((*REQUIRED[:2], "角色", *REQUIRED[2:])),
            render((*REQUIRED[:2], "Product", *REQUIRED[2:])),
            render().replace("## 内容\n任务示例", ""),
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                blocks(text)

    def test_double_draft(self):
        with tempfile.TemporaryDirectory() as d, chdir(d):
            Path("frozen.json").write_text("{}")
            Path("request.json").write_text(
                json.dumps(dict(authors=["a", "b"], headings=REQUIRED))
            )
            for name in ("host", "peer", "candidate"):
                Path(name + ".md").write_text(render())
            decisions = [
                dict(
                    module=m,
                    take="same",
                    reason="test",
                    host_anchor=m + "示例",
                    peer_anchor=m + "示例",
                    final_anchor=m + "示例",
                )
                for m in REQUIRED
            ]
            Path("decisions.json").write_text(json.dumps(decisions))
            self.assertEqual(len(first_prompt.merge()), 5)
            decisions[0]["host_anchor"] = "知识库示例"
            Path("decisions.json").write_text(json.dumps(decisions))
            with self.assertRaises(ValueError):
                first_prompt.merge()

    def test_rewrite_preserves_structure(self):
        with tempfile.TemporaryDirectory() as d, chdir(d):
            Path("baseline.md").write_text(render())
            Path("cases.json").write_text(
                '[{"id":"a","source":"F","kind":"target","messages":[{"role":"user","content":"问题"}],"expected":"回答"}]'
            )
            Path("new.md").write_text(render().replace("任务示例", "接听并答疑"))
            self.assertEqual(
                optimizer.check({"mode": "facts"}, "new.md")["structure"], "ok"
            )
            Path("new.md").write_text(
                render((*REQUIRED[:2], "产品信息", *REQUIRED[2:]))
            )
            with self.assertRaises(ValueError):
                optimizer.check({"mode": "facts"}, "new.md")
