"""The allowed_company_types rule: first emails only to the listed company types; started sequences finish."""
import pytest

from sslib import apollo as apollo_mod
from sslib.fit import fit
from sslib.gate import gate
from sslib.guard import check_contacts
from sslib.settings_override import load_settings, settings_check

GCC_ONLY = {"overrides": {"allowed_company_types": ["it_gcc", "finance_gcc"]}}
BLOCKED = "company_type_not_allowed"


def contact_reasons(kind):
    company = {"name": "Acme", "domain": "acme.in", **({"type": kind} if kind else {})}
    return check_contacts({"now": "2026-12-16T11:00:00+05:30", "candidates": [
        {"email": "asha@acme.in", "email_status": "verified", "title": "CTO", "country": "India",
         "company": company, "segment": "tech_ai_data"}]})["results"][0]["reasons"]


def gate_reasons(step, kind=None):
    return gate({"to": "asha@acme.in", "step": step, "subject": "SDR seat", "body": "Hi Asha,\nYour role.\nNikita",
                 "email_status": "verified", "company_domain": "acme.in", "company_type": kind,
                 "now": "2026-12-16T11:00:00+05:30"})["reasons"]


def run_fit(**brief):
    return fit({"brief": {"industry_match": "exact", "employee_estimate": 200, "india_presence": True, **brief},
                "family": "tech_ai_data", "roles": 3, "signals": 1})


def test_no_rule_lets_every_company_through():
    assert contact_reasons(None) == [] and gate_reasons(1) == [] and run_fit()["priority"] != "DQ"


@pytest.mark.parametrize("kind", ["it_gcc", "finance_gcc"])
def test_listed_types_pass(kind):
    load_settings(GCC_ONLY)
    assert contact_reasons(kind) == [] and gate_reasons(1, kind) == []
    assert run_fit(company_type=kind, company_type_source_url="https://acme.in/about")["priority"] != "DQ"


@pytest.mark.parametrize("kind", ["other_gcc", "other", "it_company", "finance_company", None, "saas"])
def test_everything_else_is_blocked(kind):
    load_settings(GCC_ONLY)
    assert contact_reasons(kind) == [BLOCKED] and gate_reasons(1, kind) == [BLOCKED]
    out = run_fit(company_type=kind, company_type_source_url="https://acme.in/about")
    assert (out["priority"], out["reason"]) == ("DQ", BLOCKED)


def test_gcc_claim_without_a_source_page_does_not_count():
    load_settings(GCC_ONLY)
    assert run_fit(company_type="it_gcc")["reason"] == BLOCKED


def test_followups_already_started_may_finish():
    load_settings(GCC_ONLY)
    assert gate_reasons(2) == [] and gate_reasons(5) == []


@pytest.mark.parametrize("value,ok", [([], True), (["it_gcc"], True), (["gcc"], False), ("it_gcc", False)])
def test_setting_is_validated(value, ok):
    assert settings_check({"overrides": {"allowed_company_types": value}})["ok"] is ok


def search(monkeypatch, **over):
    sent = []
    monkeypatch.setattr(apollo_mod, "_request", lambda *a, **k: sent.append(a) or {})
    apollo_mod.apollo({"action": "search_orgs", "keywords": ["real estate"], "locations": ["Pune, India"],
                       "headcount": [50, 500], **over})
    return sent[0][2]


@pytest.mark.parametrize("kind", [None, "other", "it_company"])
def test_apollo_search_is_refused_outside_the_rule(monkeypatch, kind):
    load_settings(GCC_ONLY)
    monkeypatch.setattr(apollo_mod, "_request", lambda *a, **k: pytest.fail("Apollo was called"))
    with pytest.raises(ValueError, match=BLOCKED):
        apollo_mod.apollo({"action": "search_orgs", "keywords": ["real estate"], "locations": [], "headcount": [1, 2],
                           "company_type": kind})


def test_apollo_search_uses_the_keywords_of_the_type(monkeypatch):
    load_settings(GCC_ONLY)
    body = search(monkeypatch, company_type="it_gcc")
    assert body["q_organization_keyword_tags"] == apollo_mod.TYPE_KEYWORDS["it_gcc"]
    known = search(monkeypatch, company_type="it_gcc", domain="acme.in")
    assert known["q_organization_domains_list"] == ["acme.in"] and "q_organization_keyword_tags" not in known


def test_apollo_search_is_unchanged_without_the_rule(monkeypatch):
    assert search(monkeypatch)["q_organization_keyword_tags"] == ["real estate"]
