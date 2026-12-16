import json

from sslib.yc import yc_companies


def co(domain, hiring=True, size=50, cities=("Pune",)):
    return {"name": domain, "domain": domain, "cities": list(cities), "hiring_on_yc": hiring, "team_size": size, "founders": []}


def write(config_dir, *companies):
    (config_dir / "yc-companies.json").write_text(json.dumps({"companies": list(companies)}))


def test_hiring_first_then_target_city_then_size(config_dir):
    write(config_dir, co("a.in", hiring=False, size=900), co("b.in", size=10, cities=("Chennai",)), co("c.in", size=5), co("d.in", size=80))
    out = yc_companies({"limit": 10})
    assert [c["domain"] for c in out["candidates"]] == ["d.in", "c.in", "b.in", "a.in"]
    assert out["candidates"][0]["in_target_city"] and not out["candidates"][2]["in_target_city"]


def test_contacted_blocked_and_mailbox_domains_are_skipped(config_dir, add_rows):
    add_rows("already-contacted.csv", "x@seen.in,seen.in,2026-12-01,test")
    add_rows("do-not-contact.csv", "nope.in,asked,2026-12-01")
    write(config_dir, co("seen.in"), co("nope.in"), co("mail.in"), co("ok.in"))
    out = yc_companies({"limit": 10, "skip_domains": ["mail.in"]})
    assert [c["domain"] for c in out["candidates"]] == ["ok.in"]
    assert {s["domain"]: s["reason"] for s in out["skipped"]} == {
        "seen.in": "already_contacted_or_blocked", "nope.in": "already_contacted_or_blocked", "mail.in": "already_in_mailbox"}
    assert (out["remaining"], out["total"]) == (1, 4)


def test_limit_and_missing_file(config_dir):
    write(config_dir, *[co(f"x{i}.in") for i in range(5)])
    assert len(yc_companies({"limit": 2})["candidates"]) == 2
    (config_dir / "yc-companies.json").unlink()
    assert yc_companies({}) == {"candidates": [], "skipped": [], "remaining": 0, "total": 0}


def test_shipped_list_is_india_only_and_has_domains():
    from pathlib import Path
    data = json.loads((Path(__file__).resolve().parents[1] / "config" / "yc-companies.json").read_text())["companies"]
    assert len(data) == 130 and all(c["domain"] for c in data)
    assert len({c["domain"] for c in data}) == len(data)
