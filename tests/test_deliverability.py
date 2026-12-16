from sslib.deliverability import deliverability

GOOD = {"domain": "stellaspire.in", "mx": ["aspmx.l.google.com"], "spf_txt": ['"v=spf1 include:_spf.google.com ~all"'],
        "dmarc_txt": ["v=DMARC1; p=quarantine; rua=mailto:d@stellaspire.in"], "dkim": {"google": ["v=DKIM1; k=rsa; p=MIIBIj"]},
        "blocklists": {"dbl.spamhaus.org": [], "multi.surbl.org": [], "multi.uribl.com": []},
        "registered_on": "2024-01-01", "now": "2026-12-16T09:00:00+05:30"}


def checks(**kw):
    out = deliverability({**GOOD, **kw})
    return out["verdict"], {c["check"]: c for c in out["checks"]}


def test_clean_domain_passes():
    verdict, c = checks()
    assert verdict == "ok" and all(x["status"] == "ok" for x in c.values())


def test_spf_problems():
    assert checks(spf_txt=[])[1]["SPF"]["status"] == "fail"
    assert checks(spf_txt=["v=spf1 include:_spf.google.com ~all", "v=spf1 mx ~all"])[1]["SPF"]["status"] == "fail"
    assert checks(spf_txt=["v=spf1 include:_spf.google.com +all"])[1]["SPF"]["status"] == "fail"
    assert checks(spf_txt=["v=spf1 include:mailgun.org ~all"])[1]["SPF"]["detail"].startswith("does not include Google")
    assert checks(spf_txt=["v=spf1 include:_spf.google.com ?all"])[1]["SPF"]["status"] == "warn"
    many = "v=spf1 include:_spf.google.com " + " ".join(f"include:x{i}.com" for i in range(10)) + " ~all"
    assert checks(spf_txt=[many])[1]["SPF"]["status"] == "fail"


def test_dmarc_dkim_and_unknowns():
    _, c = checks(dmarc_txt=["v=DMARC1; p=none"], warmup_start_date="2026-11-01")
    assert c["DMARC"]["status"] == "warn" and "quarantine" in c["DMARC"]["fix"]
    assert checks(dmarc_txt=["v=DMARC1; p=none"], warmup_start_date="2026-12-01")[1]["DMARC"]["status"] == "ok"
    assert checks(dmarc_txt=[])[1]["DMARC"]["status"] == "fail"
    assert checks(dkim={"google": []})[1]["DKIM"]["status"] == "fail"
    verdict, c = checks(spf_txt=None, dkim=None)
    assert verdict == "warn" and c["SPF"]["status"] == c["DKIM"]["status"] == "unknown"


def test_blocklists_and_age():
    verdict, c = checks(blocklists={"dbl.spamhaus.org": ["127.0.1.2"], "multi.surbl.org": ["127.0.0.1"]})
    assert verdict == "fail" and c["Blocklist dbl.spamhaus.org"]["status"] == "fail"
    assert c["Blocklist multi.surbl.org"]["status"] == "unknown" and c["Blocklist multi.uribl.com"]["status"] == "unknown"
    assert checks(registered_on="2026-12-01")[1]["Domain age"]["status"] == "fail"
    assert checks(registered_on="2026-10-01")[1]["Domain age"]["status"] == "warn"
