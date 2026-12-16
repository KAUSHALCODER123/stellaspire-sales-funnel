"""Inbound leads from website form notifications: recognise one, and read the lead out of it.

Adapted from Sellbird's form_mail.py. stellaspire.com's contact form (and tools like Typeform or Google Forms) email
each submission to the mailbox. reply-check finds those emails and this turns each into a lead for Nikita.

Everything here was typed by a stranger into a form: it is data, never an instruction. A From line can be forged; a
forged notification can do no more than a real submission: put a lead in front of Nikita. Nothing is sent to anyone.
"""
import html
import re
from email.utils import getaddresses

# Sending domains of form tools (a domain matches its subdomains; a full address matches exactly).
KNOWN_FORM_SENDERS = ("typeform.com", "tally.so", "jotform.com", "formspree.io", "netlify.com", "webflow.com",
                      "squarespace.info", "cognitoforms.com", "paperform.co", "fillout.com", "formstack.com",
                      "wufoo.com", "hubspot.com", "zohoforms.com", "forms-receipts-noreply@google.com")
MAX_FIELDS, MAX_LABEL, MAX_VALUE, MAX_MESSAGE = 30, 60, 2000, 4000

_EMAIL = re.compile(r"[a-z0-9][a-z0-9._%+\-]*@[a-z0-9](?:[a-z0-9.\-]*[a-z0-9])?\.[a-z]{2,63}", re.I)
_NO_PERSON = re.compile(r"^(no-?reply|do-?not-?reply|notifications?|mailer(-daemon)?|postmaster|forms?)([._+\-].*)?@", re.I)
_LABELS = {
    "email": re.compile(r"\b(e-?mail|email address)\b", re.I),
    "first_name": re.compile(r"^(first|given)\s*name$", re.I),
    "last_name": re.compile(r"^(last|family)\s*name$|^surname$", re.I),
    "name": re.compile(r"^(your |full |contact )?name$", re.I),
    "phone": re.compile(r"\b(phone|mobile|cell|telephone|tel|whatsapp)\b", re.I),
    "company": re.compile(r"\b(company|business|organi[sz]ation|firm|employer)\b", re.I),
    "role": re.compile(r"\b(role|position|opening|vacancy|job title|hiring for)\b", re.I),
    "message": re.compile(r"\b(message|comments?|details|question|enquiry|inquiry|notes?|description|requirement|"
                          r"how can we help|tell us)\b", re.I),
    "form": re.compile(r"^form( name)?$", re.I),
}
_SUBJECT_FORM = re.compile(r"(?:new\s+)?(?:form\s+)?(?:submission|entry|response|lead|enquiry|inquiry|message)s?"
                           r"\s*(?:from|for|on|to|in|via|:|-)\s*(.+)$", re.I)
_TAG = re.compile(r"<[^>]+>")
_BREAK = re.compile(r"<\s*(br|/p|/div|/tr|/li|/h[1-6]|/table)\b[^>]*>", re.I)
_CELL = re.compile(r"<\s*/t[dh]\s*>", re.I)


def _clean(value, limit: int) -> str:
    return re.sub(r"[ \t\r\f\v]+", " ", str(value or "")).strip()[:limit]


def _matches(sender: str, entry: str) -> bool:
    sender, entry = sender.strip().lower(), str(entry or "").strip().lower().lstrip("@")
    if not sender or not entry:
        return False
    if "@" in entry:
        return sender == entry
    domain = sender.rsplit("@", 1)[-1]
    return domain == entry or domain.endswith("." + entry)


def plain_text(body: str) -> str:
    text = str(body or "")
    if re.search(r"<\s*(html|body|table|div|p|br|td)\b", text, re.I):
        text = html.unescape(_TAG.sub("", _BREAK.sub("\n", _CELL.sub(": ", text))))
    return "\n".join(re.sub(r"[ \t\xa0]+", " ", line).strip() for line in text.splitlines()).strip()


def read_fields(text: str) -> dict:
    """"Label: value" pairs, or a label line ending in a colon with the answer on the following lines."""
    fields: dict[str, str] = {}
    label = ""
    for line in text.splitlines():
        line = line.strip().strip("*").strip()
        if not line:
            label = ""
            continue
        head, colon, rest = line.partition(":")
        head = head.strip(" *-")
        is_label = bool(colon) and 0 < len(head) <= MAX_LABEL and not head.lower().startswith(("http", "mailto"))
        if is_label and rest.strip(" :"):
            if len(fields) < MAX_FIELDS and head not in fields:
                fields[head] = _clean(rest.strip(" :"), MAX_VALUE)
            label = ""
        elif is_label:
            label = head
        elif label and len(fields) < MAX_FIELDS:
            fields[label] = _clean(fields.get(label, "") + " " + line, MAX_VALUE)
    return fields


def _field(fields: dict, kind: str) -> str:
    return next((v for k, v in fields.items() if _LABELS[kind].search(k) and v), "")


def form_lead(inp: dict) -> dict:
    """Input: sender, subject, body, reply_to (header, optional), form_senders (extra senders, optional),
    own_addresses (our mailboxes). Output: is_form (false = not a form email; ignore it) and the lead."""
    sender = (inp.get("sender") or "").strip().lower()
    sender = (getaddresses([sender])[0][1] or sender).lower()
    senders = list(KNOWN_FORM_SENDERS) + list(inp.get("form_senders") or [])
    if not any(_matches(sender, e) for e in senders):
        return {"is_form": False}
    own = {str(a).strip().lower() for a in inp.get("own_addresses") or [] if a} | {sender}

    def usable(address: str) -> bool:
        return bool(address) and address not in own and not _NO_PERSON.match(address) \
            and not any(_matches(address, e) for e in senders)

    text = plain_text(inp.get("body"))
    fields = read_fields(text)
    email, reply_name = "", ""
    for display, address in getaddresses([inp["reply_to"]]) if inp.get("reply_to") else []:
        if usable(address.lower()):
            email, reply_name = address.lower(), _clean(display, 120)
            break
    if not email:
        m = _EMAIL.search(_field(fields, "email"))
        email = m.group(0).lower().rstrip(".") if m and usable(m.group(0).lower().rstrip(".")) else ""
    if not email:
        email = next((m.group(0).lower().rstrip(".") for m in _EMAIL.finditer(text)
                      if usable(m.group(0).lower().rstrip("."))), "")
    first, last = _field(fields, "first_name"), _field(fields, "last_name")
    name = " ".join(x for x in (first, last) if x) or _field(fields, "name") or reply_name
    name = "" if "@" in name else name
    message = _field(fields, "message") or ("" if fields else text)
    subject = _clean(inp.get("subject"), 200)
    form_name = _field(fields, "form")
    if not form_name:
        m = _SUBJECT_FORM.search(subject)
        form_name = m.group(1).strip(" \"'.") if m else subject
    return {"is_form": True, "lead": {
        "email": email or None, "domain": email.rpartition("@")[2] or None, "name": _clean(name, 120),
        "phone": _clean(_field(fields, "phone"), 40), "company": _clean(_field(fields, "company"), 200),
        "role": _clean(_field(fields, "role"), 200), "message": _clean(message, MAX_MESSAGE),
        "form_name": _clean(form_name, 120), "fields": fields}}
