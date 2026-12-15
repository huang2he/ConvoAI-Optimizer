"""Read top-level Chinese tag blocks while preserving their Markdown bodies."""

import re

REQUIRED = ("角色", "任务", "沟通逻辑", "知识库", "规则限制", "开始")
TAG = re.compile(r"<(/?)([\u4e00-\u9fff]+)>")
MARKDOWN_TITLE = re.compile(r"^#[ \t]+(.+)$", re.M)


def validate_order(names):
    if (
        not isinstance(names, list)
        or len(names) < len(REQUIRED)
        or tuple(names[:2]) != REQUIRED[:2]
        or tuple(names[-4:]) != REQUIRED[2:]
        or any(
            not isinstance(name, str) or not re.fullmatch(r"[\u4e00-\u9fff]+", name)
            for name in names
        )
        or len(set(names)) != len(names)
    ):
        raise ValueError(
            "Use 角色, 任务, optional Chinese modules, 沟通逻辑, 知识库, 规则限制, 开始 in order"
        )


def blocks(text):
    result = {}
    active = None
    body = []
    for number, line in enumerate(text.splitlines(), 1):
        tag = TAG.fullmatch(line)
        if tag:
            closing, name = tag.groups()
            if closing:
                if name != active or not "\n".join(body).strip():
                    raise ValueError(
                        f"Unmatched or empty module {name} at line {number}"
                    )
                result[name] = "\n".join(body)
                active = None
            else:
                if active or name in result:
                    raise ValueError(
                        f"Nested or duplicate module {name} at line {number}"
                    )
                active, body = name, []
        elif active:
            if re.match(r"^\s*</?[\w-]+(?:\s+[^>]*)?>", line):
                raise ValueError(f"Put each Chinese tag on its own line at {number}")
            if re.match(r"^\s*#{5,}\s", line):
                raise ValueError(
                    f"Markdown heading deeper than four levels at line {number}"
                )
            body.append(line)
        elif line.strip():
            raise ValueError(f"Unexpected text outside modules at line {number}")
    if active:
        raise ValueError(f"Missing closing tag for {active}")
    validate_order(list(result))
    return result


def is_general(text):
    return text.lstrip().startswith("<角色>")


def headings(text):
    if is_general(text):
        return list(blocks(text))
    return [m[1].rstrip() for m in MARKDOWN_TITLE.finditer(text)]


def template_headings(name, text):
    if name == "general":
        sample = re.search(r"^```text\n(.*?)\n```$", text, re.M | re.S)
        if not sample:
            raise ValueError("Missing general prompt skeleton")
        return list(blocks(sample[1]))
    return headings(text)
