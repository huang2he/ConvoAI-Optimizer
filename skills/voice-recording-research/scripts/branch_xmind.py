"""Create an editable Zen-format XMind archive using the standard library."""

from collections import defaultdict
from pathlib import Path
import json
import textwrap
import uuid
import zipfile

TYPES = {
    "live": "执行",
    "internal": "内部操作",
    "gap": "待补原句",
    "review": "待核 · 不直接使用",
}
COLORS = {
    "root": ("#17394B", "#FFFFFF"),
    "live": ("#166257", "#FFFFFF"),
    "internal": ("#344F73", "#FFFFFF"),
    "review": ("#864326", "#FFFFFF"),
    "gap": ("#985817", "#FFFFFF"),
    "action": ("#DFEDFF", "#1B3D68"),
    "speech": ("#DDF4EC", "#164D41"),
    "raw": ("#DFF3F7", "#104B59"),
    "warn": ("#FFF0DA", "#753815"),
    "source": ("#EFF3F6", "#344C5F"),
}


def uid():
    return uuid.uuid4().hex[:26]


def node(title, kind="source", note="", target=None):
    bg, fg = COLORS[kind]
    properties = {
        "shape-class": "org.xmind.topicShape.roundedRect",
        "svg:fill": bg,
        "fo:color": fg,
        "fo:font-size": "19pt" if kind == "root" else "14pt",
        "fo:font-weight": "bold" if kind in ("root", "live", "action") else "normal",
        "line-color": "#97B5BD",
        "line-width": "2pt",
    }
    result = {
        "id": uid(),
        "class": "topic",
        "title": title,
        "style": {"id": uid(), "properties": properties},
    }
    if note:
        result["notes"] = {"plain": {"content": note}}
    if target:
        result["href"] = "xmind:#" + target
    return result


def attach(parent, *children):
    parent.setdefault("children", {"attached": []})["attached"].extend(children)


def wrap(text):
    return "\n".join(
        textwrap.fill(line, 28, replace_whitespace=False, drop_whitespace=False)
        for line in text.split("\n")
    )


def validate_map(path):
    with zipfile.ZipFile(path) as z:
        if z.testzip():
            raise ValueError("Bad ZIP entry")
        sheets = json.loads(z.read("content.json"))
        if set(json.loads(z.read("manifest.json"))["file-entries"]) != set(
            z.namelist()
        ) - {"manifest.json"}:
            raise ValueError("Invalid manifest")
    ids = set()
    targets = set()
    stack = [s["rootTopic"] for s in sheets]
    while stack:
        x = stack.pop()
        if x["id"] in ids or not x["title"].strip():
            raise ValueError("Invalid topic")
        ids.add(x["id"])
        if x.get("href"):
            targets.add(x["href"].removeprefix("xmind:#"))
        stack.extend(x.get("children", {}).get("attached", []))
    if targets - ids:
        raise ValueError("Broken XMind link")
    return len(ids)


def export_map(path, title, branches, report):
    sheets = []

    def page(name, label):
        root = node(label, "root")
        root["structureClass"] = "org.xmind.ui.logic.right"
        sheets.append(dict(id=uid(), title=name, rootTopic=root, **{"class": "sheet"}))
        return root

    home = page("00 导航", title)
    grouped = defaultdict(list)
    ids = {b["id"]: uid() for b in branches}
    for b in branches:
        grouped[(b["status"], b["sheet"])].append(b)
    for status, header in TYPES.items():
        group = node(header, status)
        for (state, name), items in grouped.items():
            if state != status:
                continue
            sheet = f"{len(sheets):02} {name}"
            root = page(sheet, header + "\n" + name)
            attach(group, node(sheet + f" · {len(items)} 项", target=root["id"]))
            for b in items:
                sc = node(b["id"] + "  " + wrap(b["scene"]), state)
                sc["id"] = ids[b["id"]]
                basis = [r["source"] + " · " + r["fact"] for r in b["basis"]]
                note = "\n".join([b["reason"], *basis, *b.get("evidence", [])])
                action = node(
                    ("坐席动作" if state == "live" else header)
                    + "\n"
                    + wrap(b["action"]),
                    "action",
                    note,
                )
                attach(sc, action)
                attach(root, sc)
                for i, c in enumerate(b["choices"]):
                    rank = (
                        ("首选", "备选 2", "备选 3")[i]
                        if state == "live"
                        else "仅供核对"
                    )
                    option = node(
                        rank + " · " + wrap(c["when"]),
                        "source" if state == "live" else "warn",
                    )
                    line = node(
                        "【" + c["kind"] + "】\n" + wrap(c["text"]),
                        "speech" if c["kind"] == "业务原文" else "raw",
                        c["text"],
                    )
                    attach(option, line, node("来源  " + wrap(c["source"])))
                    if state == "live":
                        att = {
                            "positive": "积极",
                            "neutral": "中性",
                            "engaged": "继续了解",
                        }[c["attitude"]]
                        result = {
                            "done": "已完成",
                            "partial": "部分完成",
                            "blocked": "受阻",
                            "unknown": "未确认",
                        }[c["completion"]]
                        info = f"回应{att} · 动作{result} · {c['score']:g} 分"
                        attach(
                            option,
                            node(
                                info,
                                "action",
                                c["rationale"]
                                + "\n回应 "
                                + "、".join(c["feedback_sids"])
                                + "\n同文出现于 "
                                + str(c["usage_calls"])
                                + " 通",
                            ),
                        )
                    attach(action, option)
                for c in b.get("pending_documents", []):
                    pending = node("业务原句 · 待实测，未评分", "warn")
                    attach(
                        pending,
                        node(wrap(c["text"]), "source", c["text"]),
                        node(wrap(c["source"])),
                    )
                    attach(action, pending)
                if state != "live" or len(b["choices"]) < 3:
                    attach(
                        action, node(wrap(b.get("shortfall") or b["reason"]), "warn")
                    )
                if b.get("next"):
                    flow = node("客户回应后", "action")
                    for step in b["next"]:
                        dest = step["to"]
                        label = {
                            "END": "结束",
                            "RESUME": "回到未完成步骤",
                            "WAIT": "等待",
                        }.get(dest, dest)
                        attach(
                            flow,
                            node(
                                wrap(step["when"] + " → " + label), target=ids.get(dest)
                            ),
                        )
                    attach(action, flow)
            attach(root, node("返回导航", target=home["id"]))
        if group.get("children"):
            attach(home, group)
    attach(
        home,
        node(
            "原始发言 "
            + str(report["segments"])
            + " 条 · 执行候选 "
            + str(report["selected"])
            + " 项",
            note="来源批次 " + report["run_id"] + "\n" + report["source_sha256"],
        ),
    )
    files = {
        "content.json": sheets,
        "metadata.json": dict(
            creator=dict(name="voice-recording-research"),
            activeSheetId=sheets[0]["id"],
            dataStructureVersion="2",
        ),
    }
    files["manifest.json"] = {"file-entries": {k: {} for k in files}}
    with zipfile.ZipFile(Path(path), "x", zipfile.ZIP_DEFLATED) as z:
        for filename, data in files.items():
            z.writestr(filename, json.dumps(data, ensure_ascii=False))
    report["xmind_topics"] = validate_map(path)
