from datetime import datetime

from sslib.calendar_ist import IST
from sslib.gate import gate, send_window

OK = {"to": "asha.rao@acme.in", "step": 1, "subject": "SDR seat empty since April", "body": "Hi Asha,\nYour SDR role.\nNikita",
      "email_status": "verified", "company_domain": "acme.in", "now": "2026-12-16T11:00:00+05:30"}


def run(**kw):
    return gate({**OK, **kw})


def test_clean_email_passes():
    assert run() == {"ok": True, "hold": False, "send_at": None, "reasons": []}


def test_blocks():
    assert run(to="careers@acme.in")["reasons"] == ["role_mailbox"]
    assert run(do_not_contact=["acme.in"])["reasons"] == ["do_not_contact"]
    assert run(email_status="risky")["reasons"] == ["email_not_verified"]
    assert run(thread_has_inbound=True)["reasons"] == ["they_replied"]
    assert run(emailed_today=["Asha.Rao@acme.in"])["reasons"] == ["already_emailed_today"]
    assert run(subject="")["reasons"] == ["empty_subject"]
    assert run(body="Hi {{first_name}},\nNikita")["reasons"] == ["placeholder_left"]
    assert run(body="Hi [Name],\nNikita")["reasons"] == ["placeholder_left"]
    assert run(body="<div>Hi</div>")["reasons"] == ["html_in_plain_text"]
    assert run(body="Hi​ Asha")["reasons"] == ["invisible_characters"]
    assert run(body="See stellaspire.com/jobs")["reasons"] == ["has_link"]
    assert "invalid_address" in run(to="not an email")["reasons"]


def test_paused_blocks_cold_email_but_not_a_referral_reply(set_settings):
    set_settings(paused=True)
    assert run()["reasons"] == ["paused"]
    assert run(step="referral", subject="", email_status=None, thread_has_inbound=True)["ok"]


def test_window_holds_only_in_send_mode(set_settings):
    late = "2026-12-16T20:00:00+05:30"
    assert run(now=late)["ok"]  # draft mode: Nikita sends by hand
    set_settings(send_mode="send")
    r = run(now=late)
    assert (r["ok"], r["hold"], r["send_at"]) == (False, True, "2026-12-17T07:00:00+05:30")
    assert run()["ok"]


def test_send_window_skips_weekends_and_holidays():
    assert send_window(datetime(2026, 12, 16, 6, 0, tzinfo=IST))["opens_at"] == "2026-12-16T07:00:00+05:30"
    assert send_window(datetime(2026, 12, 19, 12, 0, tzinfo=IST))["opens_at"] == "2026-12-21T07:00:00+05:30"  # Saturday
    assert send_window(datetime(2026, 12, 24, 19, 0, tzinfo=IST))["opens_at"] == "2026-12-28T07:00:00+05:30"  # Christmas
