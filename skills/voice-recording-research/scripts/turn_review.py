"""Build context windows, retrieve without a top-k cut, and check evidence locally."""

from collections import Counter, defaultdict
import hashlib
import math
import re
import unicodedata

VERSION = "2.4.0"
WEIGHTS = dict(
    feedback=25, completion=25, naturalness=20, context=15, length=10, reuse=5
)
ATTITUDE = dict(positive=5, engaged=4, neutral=3)
COMPLETION = dict(done=5, partial=3, blocked=2, unknown=1)
REJECT = re.compile(
    r"别再打|别打了|不想(听|要|参加)|不需要了|不要了|别烦|拒绝参加|投诉你|挂了吧|骗子|^(不要|不需要|没兴趣|别打)[啊呀吧，。！! ]*$"
)
WEAK = re.compile(r"[嗯哦噢呃喂哎唉诶啊哈呀。？！？，、,.!？?\s]*")
OBSTACLE = re.compile(
    r"没看到|没找到|点不开|看不到|没出来|进不去|不会|没听清|没有|发不了|发不出去"
)
REPEAT = re.compile(r"我我|你你|您您|他他|然后然后|那那|您把您把|他会向您他会向您")


def norm(s):
    return re.sub(r"[^\w]", "", unicodedata.normalize("NFKC", s)).casefold()


def seconds(row, field):
    for source in [row.get("source", {}), row]:
        v = source.get(field)
        if type(v) in (int, float) and math.isfinite(v):
            return v
    return None


def logical_groups(rows, config):
    gap = config.get("turn_gap_seconds", 3)
    if type(gap) not in (float, int) or not math.isfinite(gap) or gap <= 0:
        raise ValueError("Invalid turn_gap_seconds")
    boundaries = config.get("turn_breaks", {})
    joins = config.get("turn_joins", {})
    if set(joins) & set(boundaries):
        raise ValueError("Conflicting boundary decisions")
    for sid, why in {**boundaries, **joins}.items():
        if sid not in rows or not isinstance(why, str) or not why.strip():
            raise ValueError("Invalid turn break")
    seen = set()
    groups = []
    last = None
    for sid, r in rows.items():
        if last is None or last["conversation_id"] != r["conversation_id"]:
            reason = "call"
        elif last["message_index"] + 1 != r["message_index"]:
            reason = "excluded"
        elif r["role"] != last["role"]:
            reason = "speaker"
        elif sid in joins:
            if r["role"] != "assistant":
                raise ValueError("Only consecutive agent rows can be rejoined")
            seen.add(sid)
            reason = ""
        elif sid in boundaries:
            reason = "reviewed_break"
        else:
            end, start = seconds(last, "end_seconds"), seconds(r, "start_seconds")
            reason = "pause" if None not in (start, end) and start - end >= gap else ""
        if reason:
            groups.append(
                dict(
                    role=r["role"], call=r["conversation_id"], boundary=reason, sids=[]
                )
            )
        groups[-1]["sids"].append(sid)
        last = r
    if set(joins) != seen:
        raise ValueError("Cannot join across roles, calls or missing messages")
    return groups


def turn_windows(rows, config=None):
    groups = logical_groups(rows, config or {})
    for i, g in enumerate(groups):
        if g["role"] != "assistant":
            continue
        prev = groups[i - 1] if i and g["boundary"] == "speaker" else None
        nxt = (
            groups[i + 1]
            if i + 1 < len(groups) and groups[i + 1]["boundary"] == "speaker"
            else None
        )
        w = dict(call=g["call"], boundary=g["boundary"])
        for name, grp in [("previous", prev), ("turn", g), ("feedback", nxt)]:
            ids = (
                grp["sids"] if grp and (name == "turn" or grp["role"] == "user") else []
            )
            w[name + "_sids"] = ids
            w[name] = "".join(rows[k]["text"] for k in ids)
        # A later refusal in a second customer burst must not get lost at a pause.
        later = []
        if w["feedback_sids"]:
            for j in range(i + 2, len(groups)):
                group = groups[j]
                if (
                    group["role"] != "user"
                    or group["call"] != g["call"]
                    or group["boundary"] not in ("pause", "reviewed_break")
                ):
                    break
                later.extend(group["sids"])
        w["followup_sids"] = later
        w["signal"] = signal(w["feedback"])
        if later and signal("".join(rows[k]["text"] for k in later)) == "refusal_risk":
            w["signal"] = "refusal_risk"
        w["fingerprint"] = hashlib.sha256(norm(w["turn"]).encode()).hexdigest()
        yield w


def signal(text):
    if not text.strip():
        return "absent"
    if REJECT.search(text):
        return "refusal_risk"
    if WEAK.fullmatch(text):
        return "ambiguous"
    if OBSTACLE.search(text):
        return "factual_or_obstacle"
    return "needs_review"


def aggregate(windows):
    groups = defaultdict(list)
    for w in windows:
        groups[w["fingerprint"]].append(w)
    return {
        fp: dict(
            occurrences=len(items),
            calls=len({w["call"] for w in items}),
            signals=Counter(w["signal"] for w in items),
            starts=[w["turn_sids"][0] for w in items],
        )
        for fp, items in groups.items()
    }


def grams(s):
    s = norm(s)
    return set(s[i : i + 2] for i in range(len(s) - 1))


def retrieve(branches, windows, docs):
    """Score each action against every turn/document; zero overlaps remain inspectable."""
    pool = []
    for w in windows:
        pool.append(("sid", w["turn_sids"][0], w["turn"], w["previous"], w["signal"]))
    for k, d in docs.items():
        pool.append(("doc", k, d["text"], "", "document"))
    indexed = [(typ, k, norm(t), grams(t), grams(p), sig) for typ, k, t, p, sig in pool]
    freq = Counter(g for _, _, _, ts, _, _ in indexed for g in ts)
    weights = {g: 1 + math.log((len(pool) + 1) / (f + 1)) for g, f in freq.items()}
    for b in branches:
        if b["status"] == "internal":
            continue
        terms = b.get("terms", [])
        if not isinstance(terms, list) or any(
            not isinstance(s, str) or not norm(s) for s in terms
        ):
            raise ValueError("Invalid recall terms")
        action = grams(b["action"])
        scene = grams(b["scene"])
        anchors = {norm(t) for t in terms}
        for t in terms:
            action.update(grams(t))
        reviewed = {
            ("sid", c["sid"]) if c.get("sid") else ("doc", c.get("doc"))
            for c in b.get("candidates", [])
        }
        found = []
        for typ, k, t, ts, ps, sig in indexed:
            exact = sum(x in t for x in anchors)
            overlap = action & ts
            context = scene & ps
            score = (
                10 * exact
                + sum(weights[g] for g in sorted(overlap)) / (len(ts) + 1) ** 0.35
            )
            score += sum(weights.get(g, 1) for g in sorted(context)) * 0.55
            supplied = (typ, k) in reviewed
            linked = typ == "doc" and b["id"] in docs[k].get("branches", [])
            if not (score or supplied or linked):
                continue
            found.append(
                dict(
                    branch=b["id"],
                    kind=typ,
                    key=k,
                    similarity=round(score, 4),
                    signal=sig,
                    reviewed_input=supplied,
                    linked_document=linked,
                    match="action"
                    if exact or overlap
                    else "context"
                    if context
                    else "linked"
                    if linked
                    else "manual",
                )
            )
        found.sort(key=lambda v: (not v["linked_document"], -v["similarity"], v["key"]))
        yield b["id"], found


def score(c, text, rows, idx, stats, config, doc=None):
    """Explicit contextual judgements are required. A keyword cannot prove success."""
    veto = []

    def rating(field):
        x = c.get(field)
        return x if type(x) is int and 1 <= x <= 5 else 0

    def explained(field):
        return isinstance(c.get(field), str) and bool(c[field].strip())

    is_doc = doc is not None
    key = c.get("evidence_turn") if is_doc else c.get("sid")
    w = idx.get(key)
    if not is_doc and not w:
        raise ValueError("Use first SID of complete turn: " + str(key))
    if is_doc and doc.get("kind") not in ("spoken", "revision_spoken"):
        veto.append("rule_or_unclassified")
    if w and text != w["turn"]:
        veto.append("different_wording")
    if key and not w:
        veto.append("bad_evidence")
    band = config.get("length_band", [8, 42])
    if (
        not isinstance(band, list)
        or len(band) != 2
        or any(type(x) != int for x in band)
        or not 0 < band[0] <= band[1]
    ):
        raise ValueError("Invalid length_band")
    n = len(norm(text))
    outside = not band[0] <= n <= band[1]
    if outside and not explained("length_reason"):
        veto.append("length_review_needed")
    if not n or re.fullmatch(r"(嗯|哦|啊|好的|好|行|是|对|喂|可以|没错)+", norm(text)):
        veto.append("fragment")
    if REPEAT.search(text) and not explained("fluency_reason"):
        veto.append("disfluency")
    if c.get("coherent") is not True or not explained("rationale"):
        veto.append("context_unchecked")
    if min(
        rating(x) for x in ["naturalness", "fit", "clarity", "context"]
    ) < 4 or not rating("reuse"):
        veto.append("quality_review")
    parts = dict(
        naturalness=rating("naturalness"),
        context=rating("context"),
        length=3 if outside else 5,
        reuse=rating("reuse"),
    )
    fp = hashlib.sha256(norm(text).encode()).hexdigest()
    group = stats.get(fp, dict(calls=0, occurrences=0, signals={}))
    record = dict(
        spoken_chars=n,
        breakdown=parts,
        score=None,
        usage_calls=group["calls"],
        usage_count=group["occurrences"],
        signals=group["signals"],
        fingerprint=fp,
        rationale=c.get("rationale"),
        length_reason=c.get("length_reason"),
    )
    if w:
        att = c.get("attitude")
        action = c.get("completion")
        business = c.get("business_result", "unknown")
        if att not in ATTITUDE:
            veto.append("negative_or_unclear")
        if action not in COMPLETION:
            veto.append("missing_action_result")
        if business not in (
            "eligible",
            "ineligible",
            "partial",
            "completed",
            "unknown",
            "other",
        ):
            raise ValueError("Invalid business_result")
        if c.get("turn_sids") != w["turn_sids"]:
            veto.append("incomplete_turn")
        if not w["previous_sids"] and not (
            c.get("opening") is True and rows[key]["message_index"] == 0
        ):
            veto.append("missing_prior_context")
        if c.get("feedback_sid") != (w["feedback_sids"] or [None])[0]:
            veto.append("wrong_feedback_sid")
        if w["signal"] in ("absent", "ambiguous", "refusal_risk"):
            veto.append(w["signal"])
        if w["signal"] == "factual_or_obstacle" and not explained("feedback_reason"):
            veto.append("clarify_negation")
        if any(
            set(rows[s]["flags"])
            & {"damaged", "mixed", "unknown", "role_check", "empty"}
            for s in w["turn_sids"] + w["previous_sids"] + w["feedback_sids"]
        ):
            veto.append("unclear_context")
        if any("sensitive" in rows[s]["flags"] for s in w["turn_sids"]):
            veto.append("sensitive")
        if w["followup_sids"] and not explained("feedback_reason"):
            veto.append("review_later_feedback")
        if group["signals"].get("refusal_risk") and not explained("cross_call_reason"):
            veto.append("mixed_results")
        record.update(
            attitude=att,
            completion=action,
            business_result=business,
            feedback_sids=w["feedback_sids"],
            previous_sids=w["previous_sids"],
            followup_sids=w["followup_sids"],
            turn_sids=w["turn_sids"],
            feedback_reason=c.get("feedback_reason"),
            cross_call_reason=c.get("cross_call_reason"),
        )
        parts.update(
            feedback=ATTITUDE.get(att, 0), completion=COMPLETION.get(action, 0)
        )
        if not veto:
            record["score"] = sum(WEIGHTS[k] * v for k, v in parts.items()) / 5
    elif is_doc:
        if any(
            k in c
            for k in [
                "attitude",
                "completion",
                "feedback_sid",
                "turn_sids",
                "business_result",
            ]
        ):
            veto.append("unsupported_feedback")
        if group["signals"].get("refusal_risk"):
            veto.append("prior_refusal_review")
    return record, veto
