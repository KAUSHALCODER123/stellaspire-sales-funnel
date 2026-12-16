import json
import urllib.error

import pytest

from sslib import ats as ats_mod
from sslib.ats import AtsError, ats, detect, title_matches


class Resp:
    def __init__(self, data):
        self.data = data

    def read(self, n=-1):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def feed(monkeypatch, payload=None, error=None):
    seen = {}

    def fake(req, timeout):
        seen["url"] = req.full_url
        if error:
            raise error
        return Resp(json.dumps(payload).encode())

    monkeypatch.setattr(ats_mod.urllib.request, "urlopen", fake)
    return seen


def test_detect_prefers_the_board_named_like_the_company():
    page = ('<a href="https://jobs.lever.co/otherco">x</a> <a href="https://boards.greenhouse.io/acmetech">Jobs</a>'
            '<script src="https://boards.greenhouse.io/embed/job_board/js?for=acmetech"></script>')
    assert detect(page, "acmetech.in") == {"ats": "greenhouse", "token": "acmetech",
                                           "board_url": "https://boards.greenhouse.io/acmetech"}
    assert detect("jobs.ashbyhq.com\\/acme", "acme.io")["ats"] == "ashby"
    assert detect('<script src="https://boards.greenhouse.io/embed.js">', "acme.in") is None


def test_detect_refuses_an_agency_page_with_many_boards():
    page = " ".join(f"https://jobs.lever.co/client{i}" for i in range(3))
    assert detect(page, "staffing.in") is None


def test_title_matching():
    assert title_matches("Sr. Backend Engineer", "Senior Back-end Engineer, Payments")
    assert title_matches("VP of Sales", "Vice President Sales")
    assert not title_matches("CEO", "Executive Assistant to the CEO")
    assert not title_matches("Backend Engineer", "Frontend Engineer")


def test_read_greenhouse_marks_role_active(monkeypatch):
    seen = feed(monkeypatch, {"departments": [{"name": "Engineering", "jobs": [
        {"id": 1, "title": "Backend Engineer", "location": {"name": "Pune"}, "first_published": "2026-12-01T10:00:00Z",
         "absolute_url": "https://boards.greenhouse.io/acme/jobs/1"}]},
        {"name": "No Department", "jobs": [{"id": 1, "title": "Backend Engineer"}]}]})
    out = ats({"action": "read", "ats": "greenhouse", "token": "acme", "title": "Backend Engineer"})
    assert seen["url"] == "https://boards-api.greenhouse.io/v1/boards/acme/departments"
    assert out["status"] == "active" and out["count"] == 1
    assert out["matches"][0] == {"title": "Backend Engineer", "department": "Engineering", "location": "Pune",
                                 "posted_at": "2026-12-01", "url": "https://boards.greenhouse.io/acme/jobs/1"}


def test_read_lever_ashby_workable(monkeypatch):
    feed(monkeypatch, [{"text": "SDR", "categories": {"team": "Sales", "location": "Mumbai"}, "createdAt": 1764547200000,
                        "hostedUrl": "u"}])
    out = ats({"action": "read", "ats": "lever", "token": "acme", "title": "Account Executive"})
    assert out["status"] == "closed" and out["postings"][0]["posted_at"] == "2025-12-01"
    feed(monkeypatch, {"jobs": [{"title": "Designer", "isListed": False}, {"title": "QA Engineer", "publishedAt": "2026-11-20"}]})
    assert [p["title"] for p in ats({"action": "read", "ats": "ashby", "token": "a"})["postings"]] == ["QA Engineer"]
    feed(monkeypatch, {"jobs": [{"title": "Ops Lead", "city": "Pune", "country": "India", "published_on": "2026-12-02"}]})
    assert ats({"action": "read", "ats": "workable", "token": "a"})["postings"][0]["location"] == "Pune, India"


def test_read_errors(monkeypatch):
    feed(monkeypatch, error=urllib.error.HTTPError("u", 404, "nf", {}, None))
    with pytest.raises(AtsError, match="ats_board_not_found"):
        ats({"action": "read", "ats": "lever", "token": "gone"})
    feed(monkeypatch, error=urllib.error.URLError("down"))
    with pytest.raises(AtsError, match="ats_unreachable"):
        ats({"action": "read", "ats": "lever", "token": "x"})
    with pytest.raises(ValueError):
        ats({"action": "read", "ats": "keka", "token": "x"})
