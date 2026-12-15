"""Validate the bundled handoff schema subset with Python's standard library."""

import argparse
import json
from pathlib import Path

SCHEMA = json.loads(
    (Path(__file__).resolve().parents[1] / "references/handoff.schema.json").read_text()
)


def check(value, rule, name):
    if "const" in rule and value != rule["const"]:
        raise ValueError(name + " unexpected value")
    kind = rule.get("type")
    if kind and not isinstance(value, dict(object=dict, array=list, string=str)[kind]):
        raise ValueError(name + " expected " + kind)
    if kind == "string" and len(value.strip()) < rule.get("minLength", 0):
        raise ValueError(name + " empty")
    if kind == "array":
        if (
            not rule.get("minItems", 0)
            <= len(value)
            <= rule.get("maxItems", len(value))
        ):
            raise ValueError(name + " wrong length")
        for i, item in enumerate(value):
            check(item, rule.get("items", {}), f"{name}[{i}]")
    if isinstance(value, dict):
        for key in rule.get("required", []):
            if key not in value:
                raise ValueError(name + " missing " + key)
        for k, row in value.items():
            check(
                row,
                rule.get("properties", {}).get(k, rule.get("additionalProperties", {})),
                name + "." + k,
            )


def validate(data):
    check(data, SCHEMA, "handoff")
    for variant in SCHEMA["oneOf"]:
        if all(
            data[key] == variant["properties"][key]["const"]
            for key in ("mode", "status")
        ):
            return check(data, variant, "handoff")
    raise ValueError("unknown mode/status")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    data = json.loads(p.parse_args().file.read_text())
    try:
        validate(data)
    except ValueError as e:
        p.error(str(e))
    print("valid", data["mode"], data["status"])
