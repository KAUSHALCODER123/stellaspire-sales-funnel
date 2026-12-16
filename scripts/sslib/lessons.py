"""Which groups of outreach get replies: the numbers behind the weekly SS/Lessons note.

Adapted from Sellbird's analyst (reply rates by campaign and segment, with insights). The weekly report used to work
these numbers out by hand; now it passes one row per thread and gets the rates, and only comparisons with enough
data become lesson candidates. Lessons stay about style and targeting: nothing here touches caps or rules.
"""
DIMENSIONS = ("family", "city", "campaign", "subject_style", "opener", "ask_style")
MIN_GROUP = 10  # contacted threads a group needs before its rate means anything
MIN_LIFT = 1.5  # a group must reply at least this many times the rest's rate (or half of it) to be a lesson


def _rate(n: int, d: int) -> float | None:
    return round(n / d, 3) if d else None


def lessons(inp: dict) -> dict:
    """Input: threads: [{family, city, campaign, subject_style, opener, ask_style, replied, interested, bounced,
    reply_step}] for the last 4 weeks (reply_step = the step whose email got the reply, or null).
    Output: totals, per-dimension group rates, reply counts by step, and lesson candidates with their numbers."""
    threads = [t for t in inp["threads"] if isinstance(t, dict)]
    total = len(threads)
    replied = sum(bool(t.get("replied")) for t in threads)
    out = {"contacted": total, "replied": replied, "reply_rate": _rate(replied, total),
           "interested": sum(bool(t.get("interested")) for t in threads),
           "bounced": sum(bool(t.get("bounced")) for t in threads), "groups": {}, "by_step": {}, "candidates": []}
    out["interested_rate"] = _rate(out["interested"], total)
    for t in threads:
        if t.get("replied") and t.get("reply_step"):
            key = str(t["reply_step"])
            out["by_step"][key] = out["by_step"].get(key, 0) + 1
    for dim in DIMENSIONS:
        groups: dict[str, list[dict]] = {}
        for t in threads:
            if t.get(dim):
                groups.setdefault(str(t[dim]), []).append(t)
        rows = []
        for value, members in sorted(groups.items()):
            n, r = len(members), sum(bool(m.get("replied")) for m in members)
            i = sum(bool(m.get("interested")) for m in members)
            rows.append({"value": value, "contacted": n, "replied": r, "reply_rate": _rate(r, n),
                         "interested": i, "interested_rate": _rate(i, n), "enough_data": n >= MIN_GROUP})
            rest_n, rest_r = total - n, replied - r
            if n < MIN_GROUP or rest_n < MIN_GROUP:
                continue
            mine, rest = r / n, rest_r / rest_n
            if (rest == 0 and r >= 2) or (rest > 0 and mine >= MIN_LIFT * rest and r >= 2):
                kind = "better"
            elif rest > 0 and mine * MIN_LIFT <= rest and rest_r >= 2:
                kind = "worse"
            else:
                continue
            out["candidates"].append({"dimension": dim, "value": value, "kind": kind,
                                      "evidence": f"{dim} {value}: {r}/{n} replies vs {rest_r}/{rest_n} for the rest"})
        out["groups"][dim] = rows
    out["too_early"] = not out["candidates"]
    return out
