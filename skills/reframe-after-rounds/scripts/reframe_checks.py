"""Check the reason for a structural rewrite and the historical tests to preserve."""


def supports_rewrite(r, fields, need):
    triggers = r.get("triggers", [])
    if not triggers:
        return False
    for t in triggers:
        fields(t, "type evidence impact")
        need(
            t["type"] in ("duplicate", "conflict", "growth"),
            "version count cannot trigger rewrite",
        )
        if t["type"] == "growth":
            fields(t, "behavior_delta")
            need(t["before"] > 0 and t["after"] > t["before"], "no measured growth")
        else:
            need(
                isinstance(t["locations"], list) and len(set(t["locations"])) > 1,
                "cite both locations",
            )
    return True


def check_history(r, case_ids, fields, need):
    fields(r, "regression_ids")
    need(
        set(r["regression_ids"]) <= case_ids,
        "historical cases missing",
    )
    if "headings" in r:
        fields(r, "framework_authorization")
