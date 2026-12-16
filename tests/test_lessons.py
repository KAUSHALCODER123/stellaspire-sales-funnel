from sslib.lessons import lessons


def rows(n, replied, **kw):
    return [{**kw, "replied": i < replied, "interested": False, "reply_step": 2 if i < replied else None} for i in range(n)]


def test_rates_and_a_better_group():
    threads = rows(20, 6, family="bfsi", subject_style="role_age") + rows(30, 2, family="growth", subject_style="pain_line")
    out = lessons({"threads": threads})
    assert (out["contacted"], out["replied"], out["reply_rate"], out["by_step"]) == (50, 8, 0.16, {"2": 8})
    kinds = {(c["dimension"], c["value"], c["kind"]) for c in out["candidates"]}
    assert ("family", "bfsi", "better") in kinds and ("family", "growth", "worse") in kinds
    assert "6/20 replies vs 2/30" in next(c["evidence"] for c in out["candidates"] if c["value"] == "bfsi")
    assert not out["too_early"]


def test_small_groups_never_become_lessons():
    out = lessons({"threads": rows(5, 4, city="Pune") + rows(8, 0, city="Indore")})
    assert out["candidates"] == [] and out["too_early"]
    assert all(not g["enough_data"] for g in out["groups"]["city"])
