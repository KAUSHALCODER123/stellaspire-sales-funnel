from sslib.email_verify import build, email_verify, learn_pattern, pattern_of

BASE = {"first_name": "Asha", "last_name": "Rao", "domain": "acme.in", "mx_hosts": ["aspmx.l.google.com"]}


def run(**kw):
    return email_verify({**BASE, **kw})


def test_patterns_build_and_reverse():
    assert build("{fi}{l}", "Asha", "Rao", "https://www.acme.in/") == "arao@acme.in"
    assert pattern_of("asha.rao@acme.in", "Asha", "Rao") == "{f}.{l}"
    assert pattern_of("nobody@acme.in", "Asha", "Rao") is None


def test_known_contacts_beat_site_addresses():
    known = [{"email": "ravi.kumar@acme.in", "first_name": "Ravi", "last_name": "Kumar"},
             {"email": "meena.iyer@acme.in", "first_name": "Meena", "last_name": "Iyer"}]
    assert learn_pattern("acme.in", known, ["j_smith@acme.in"]) == ("{f}.{l}", 0.95, "known_contacts")
    assert learn_pattern("acme.in", [], ["j.smith@acme.in", "hr@acme.in"])[0] == "{fi}.{l}"
    assert learn_pattern("acme.in", [], ["hr@acme.in", "x@other.in"]) == ("{f}.{l}", 0.3, "default")


def test_apollo_verified_on_pattern_is_verified():
    known = [{"email": "ravi.kumar@acme.in", "first_name": "Ravi", "last_name": "Kumar"}]
    r = run(email="asha.rao@acme.in", email_status="verified", known=known)
    assert (r["status"], r["sendable"], r["mx_type"]) == ("verified", True, "google")


def test_off_pattern_address_is_risky_when_pattern_is_strong():
    known = [{"email": "ravi.kumar@acme.in", "first_name": "Ravi", "last_name": "Kumar"}]
    r = run(email="arao@acme.in", email_status="verified", known=known)
    assert r["status"] == "risky" and r["reasons"] == ["does_not_fit_company_pattern"] and not r["sendable"]


def test_weak_evidence_does_not_overrule_apollo():
    assert run(email="arao@acme.in", email_status="verified")["status"] == "verified"


def test_the_address_itself_is_not_its_own_evidence():
    known = [{"email": "arao@acme.in", "first_name": "Asha", "last_name": "Rao"}]
    assert run(email="arao@acme.in", email_status="verified", known=known)["status"] == "verified"


def test_invalid_and_guess_cases():
    assert run(email="asha.rao@acme.in", email_status="verified", mx_hosts=[])["reasons"] == ["domain_has_no_mx"]
    assert run(email="asha@gmail.com", email_status="verified")["reasons"] == ["off_company_domain"]
    assert run(email="careers@acme.in", email_status="verified")["reasons"] == ["role_mailbox"]
    assert run(email="asha.rao@acme.in", email_status="invalid")["status"] == "invalid"
    assert run(email="asha.rao@acme.in", email_status="extrapolated")["status"] == "guess"
    r = run(email="", email_status="")
    assert r["status"] == "guess" and r["suggested"] == "asha.rao@acme.in" and not r["sendable"]


def test_subdomain_mailbox_and_unchecked_mx():
    r = run(email="asha.rao@mail.acme.in", email_status="verified", mx_hosts=None)
    assert r["status"] == "verified" and r["reasons"] == ["mx_not_checked"] and r["mx_type"] == "unknown"
