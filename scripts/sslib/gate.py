"""The last check before an email is sent or a draft is created, and the India send window.

Adapted from Sellbird's gate.py (deterministic pre-send gate) and send_window.py (office hours in the recipient's
time zone). check-contacts and check-email run earlier in the run; this runs at the moment of delivery, so it catches
what changed in between: a reply arrived, the person opted out, the address was already written to today, or the
final text picked up a placeholder, a link or markup.

Every prospect is in India, so the recipient's zone is IST. The window only holds emails in `send` mode: a draft
waits for Nikita, who sends it by hand.
"""
import re
from datetime import datetime, time, timedelta

from .calendar_ist import IST, non_working_day, now_ist
from .config import company_type_allowed, rows, settings
from .guard import ROLE_MAILBOXES, _blocked, _norm

WINDOW_OPEN, WINDOW_CLOSE = time(7, 0), time(19, 0)  # IST, on Indian working days; the 07:07 daily run falls inside
MAX_SUBJECT_CHARS, MAX_BODY_WORDS = 90, 220  # hard ceilings; check-email keeps emails far shorter
EMAIL = re.compile(r"^[a-z0-9._%+'-]+@[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,}$")
PLACEHOLDER = re.compile(r"\{\{?\s*\w+\s*\}?\}|\[(?:first ?name|name|company|role|city)\]|<(?:first ?name|company|role)>", re.I)
HTML = re.compile(r"<\s*(?:html|body|div|table|img|a|span|p|br)\b", re.I)
LINK = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|in|io|co|net|org|ai|app)(?:/|\b)", re.I)
INVISIBLE = re.compile("[­​-‏⁠﻿]")


def send_window(now: datetime) -> dict:
    """Is the India office-hours window open now, and if not, when it next opens."""
    now = now.astimezone(IST)
    day = now.date()
    if non_working_day(day) is None and WINDOW_OPEN <= now.time() < WINDOW_CLOSE:
        return {"open": True, "opens_at": None}
    if non_working_day(day) is None and now.time() < WINDOW_OPEN:
        return {"open": False, "opens_at": datetime.combine(day, WINDOW_OPEN, IST).isoformat()}
    for _ in range(30):
        day += timedelta(days=1)
        if non_working_day(day) is None:
            return {"open": False, "opens_at": datetime.combine(day, WINDOW_OPEN, IST).isoformat()}
    return {"open": False, "opens_at": None}


def gate(inp: dict) -> dict:
    """Input: to, step (1 to 5, or "referral" for a reply in a thread), subject (step 1), body (the final text from
    compose), email_status (from email-verify), company_domain, company_type (step 1), thread_has_inbound (a reply from them is in the
    thread), do_not_contact (addresses and domains), emailed_today (addresses already sent or drafted to today),
    now. Output: ok (deliver now), hold (deliver later, at send_at), reasons."""
    cfg = settings()
    to = _norm(inp.get("to"))
    step = inp.get("step")
    cold = step != "referral"
    subject, body = (inp.get("subject") or "").strip(), (inp.get("body") or "").strip()
    company_domain = _norm(inp.get("company_domain"))
    reasons = []
    if not EMAIL.match(to):
        reasons.append("invalid_address")
    if to.partition("@")[0] in ROLE_MAILBOXES:
        reasons.append("role_mailbox")
    entries = {_norm(r.get("value")) for r in rows("do-not-contact.csv")} | {_norm(v) for v in inp.get("do_not_contact") or []}
    if _blocked(to, company_domain, entries - {""}):
        reasons.append("do_not_contact")
    if cold and inp.get("email_status") != "verified":
        reasons.append("email_not_verified")
    if cold and inp.get("thread_has_inbound"):
        reasons.append("they_replied")  # handle-replies owns this thread now
    if cold and to in {_norm(e) for e in inp.get("emailed_today") or []}:
        reasons.append("already_emailed_today")
    if step == 1 and not company_type_allowed(inp.get("company_type")):  # follow-ups already started may finish
        reasons.append("company_type_not_allowed")
    if cold and cfg.get("paused"):
        reasons.append("paused")
    if step == 1 and not subject:
        reasons.append("empty_subject")
    if len(subject) > MAX_SUBJECT_CHARS:
        reasons.append("subject_too_long")
    if not body:
        reasons.append("empty_body")
    if len(body.split()) > MAX_BODY_WORDS:
        reasons.append("body_too_long")
    text = f"{subject}\n{body}"
    if PLACEHOLDER.search(text):
        reasons.append("placeholder_left")
    if HTML.search(body):
        reasons.append("html_in_plain_text")
    if INVISIBLE.search(text):
        reasons.append("invisible_characters")
    if cold and LINK.search(text):
        reasons.append("has_link")
    hold, send_at = False, None
    if not reasons and cfg.get("send_mode") == "send":
        window = send_window(now_ist(inp.get("now")))
        hold, send_at = not window["open"], window["opens_at"]
    return {"ok": not reasons and not hold, "hold": hold, "send_at": send_at, "reasons": reasons}
