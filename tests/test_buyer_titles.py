"""The allowed_buyer_titles rule: only these job titles get a first email, whatever the role family."""
import pytest

from sslib.guard import check_contacts
from sslib.roles import FAMILIES, buyer_rank
from sslib.settings_override import load_settings, settings_check

TITLES = ["CFO", "Chief Financial Officer", "Founder", "HR Manager", "Human Resources Manager", "Head of HR", "HR Head",
          "Head of Human Resources", "HR Director", "Director of HR", "CHRO", "Chief Human Resources Officer",
          "Talent Acquisition Manager", "Head of Talent Acquisition", "Talent Acquisition Head"]


def reasons(title, family="tech_ai_data"):
    return check_contacts({"now": "2026-12-16T11:00:00+05:30", "candidates": [
        {"email": "asha@acme.in", "email_status": "verified", "title": title, "country": "India",
         "company": {"name": "Acme", "domain": "acme.in"}, "segment": family}]})["results"][0]["reasons"]


@pytest.mark.parametrize("family", FAMILIES)
def test_listed_titles_pass_in_every_family_and_others_do_not(family):
    load_settings({"overrides": {"allowed_buyer_titles": TITLES}})
    for title in ("Co-Founder & CEO", "CFO", "Senior HR Manager", "Vice President and Head of HR", "CHRO, India"):
        assert reasons(title, family) == [], title
    for title in ("CTO", "VP Engineering", "CEO", "COO", "Head of Sales", None):
        assert reasons(title, family) == ["title_not_buyer"], title


def test_list_order_is_the_preference():
    load_settings({"overrides": {"allowed_buyer_titles": TITLES}})
    assert buyer_rank("CFO", "growth") < buyer_rank("HR Manager", "growth")


def test_without_the_rule_the_family_list_applies():
    assert reasons("CTO") == [] and reasons("HR Manager") == ["title_not_buyer"]


@pytest.mark.parametrize("value,ok", [([], True), (TITLES, True), ("CFO", False), (["--"], False), ([""], False)])
def test_setting_is_validated(value, ok):
    assert settings_check({"overrides": {"allowed_buyer_titles": value}})["ok"] is ok
