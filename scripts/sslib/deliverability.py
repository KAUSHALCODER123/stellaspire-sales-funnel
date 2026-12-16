"""Is the sending domain safe to cold email from? Grades DNS answers the run looked up with nslookup.

Rules adapted from Sellbird's deliverability.py (SPF, DMARC, DKIM, MX, domain blocklists, domain age, with a fix
for each failure). No network calls here: the setup check passes what it found. A lookup passed as null means it
was not done or failed, which is UNKNOWN, never a pass.
"""
from datetime import date

from .calendar_ist import now_ist

OK, WARN, FAIL, UNKNOWN = "ok", "warn", "fail", "unknown"
SPF_LOOKUP_TERMS = ("include", "a", "mx", "ptr", "exists", "redirect")
MIN_DOMAIN_AGE_DAYS, GOOD_DOMAIN_AGE_DAYS = 30, 90
# Answers that mean the list refused the query (public resolvers), not that the domain is listed.
REFUSED = {"dbl.spamhaus.org": lambda ip: ip.startswith("127.255.255."),
           "multi.surbl.org": lambda ip: ip == "127.0.0.1",
           "multi.uribl.com": lambda ip: ip == "127.0.0.1"}
BLOCKLISTS = tuple(REFUSED)
MANUAL_LOOKUP = {"dbl.spamhaus.org": "https://check.spamhaus.org", "multi.surbl.org": "https://www.surbl.org/surbl-analysis",
                 "multi.uribl.com": "https://admin.uribl.com/"}


def _check(name, status, detail, fix=""):
    return {"check": name, "status": status, "detail": detail, "fix": fix}


def _mx(domain, hosts):
    if hosts is None:
        return _check("MX", UNKNOWN, "not looked up")
    if not hosts:
        return _check("MX", FAIL, "no MX record: replies and bounces have nowhere to go",
                      "Add the Google Workspace MX records at the domain provider.")
    google = any("google" in h.lower() for h in hosts)
    return _check("MX", OK if google else WARN, ", ".join(hosts[:3]),
                  "" if google else "The MX is not Google Workspace; check this is the mailbox the funnel sends from.")


def _spf(domain, txt):
    if txt is None:
        return _check("SPF", UNKNOWN, "not looked up")
    records = [t.strip().strip('"') for t in txt if t.strip().strip('"').lower().startswith("v=spf1")]
    if not records:
        return _check("SPF", FAIL, "no SPF record", f"Add one TXT record on {domain}: v=spf1 include:_spf.google.com ~all")
    if len(records) > 1:
        return _check("SPF", FAIL, f"{len(records)} SPF records: receivers treat that as none",
                      "Keep one SPF record: put every include in a single v=spf1 line and delete the others.")
    spf = records[0]
    terms = spf.lower().split()
    if "+all" in terms or "all" in terms:
        return _check("SPF", FAIL, f"'+all' lets anyone send as you: {spf}", "End the SPF record with ~all.")
    lookups = sum(t.lstrip("+-~?").split(":")[0].split("=")[0].split("/")[0] in SPF_LOOKUP_TERMS for t in terms)
    if lookups > 10:
        return _check("SPF", FAIL, f"{lookups} DNS lookups (limit 10): SPF will fail",
                      "Remove the includes for services that no longer send mail for this domain.")
    if "include:_spf.google.com" not in terms:
        return _check("SPF", FAIL, f"does not include Google: {spf}", "Add include:_spf.google.com to the SPF record.")
    if "?all" in terms:
        return _check("SPF", WARN, f"'?all' is neutral: {spf}", "End the SPF record with ~all.")
    if not any(t.lstrip("+-~?") == "all" or t.startswith("redirect=") for t in terms):
        return _check("SPF", WARN, f"no 'all' at the end: {spf}", "End the SPF record with ~all.")
    return _check("SPF", OK, spf)


def _dmarc(domain, txt, warmup_days):
    if txt is None:
        return _check("DMARC", UNKNOWN, "not looked up")
    records = [t.strip().strip('"') for t in txt if t.strip().strip('"').lower().startswith("v=dmarc1")]
    if not records:
        return _check("DMARC", FAIL, "no DMARC record (Gmail and Yahoo require one for bulk senders)",
                      f"Add a TXT record at _dmarc.{domain}: v=DMARC1; p=none; rua=mailto:dmarc@{domain}")
    if len(records) > 1:
        return _check("DMARC", FAIL, f"{len(records)} DMARC records: receivers ignore them all",
                      f"Keep one TXT record at _dmarc.{domain} and delete the others.")
    tags = {k.strip().lower(): v.strip().lower() for k, v in
            (part.split("=", 1) for part in records[0].split(";") if "=" in part)}
    policy = tags.get("p", "")
    if not policy:
        return _check("DMARC", WARN, f"no p= policy: {records[0]}", "Add p=none to the DMARC record.")
    if policy == "none" and warmup_days is not None and warmup_days > 30:
        return _check("DMARC", WARN, f"p=none after the first month: {records[0]}",
                      "Change p=none to p=quarantine once the DMARC reports look clean.")
    return _check("DMARC", OK, records[0])


def _dkim(domain, found):
    """found: {selector: [txt records]}; null = not looked up."""
    if found is None:
        return _check("DKIM", UNKNOWN, "not looked up")
    for selector, records in found.items():
        for r in records or []:
            flat = r.replace(" ", "").replace('"', "")
            if "p=" in flat and "p=;" not in flat + ";":
                return _check("DKIM", OK, f"selector '{selector}' found")
    tried = ", ".join(found) or "none"
    return _check("DKIM", FAIL, f"no DKIM key at the selectors tried ({tried})",
                  "In Google Admin, Apps > Gmail > Authenticate email: generate the key, add the TXT record it shows, "
                  "then press Start authentication.")


def _blocklists(domain, answers):
    """answers: {zone: [A records]} ([] = not listed); a missing zone or null = not looked up."""
    out = []
    for zone in BLOCKLISTS:
        hits = None if answers is None else answers.get(zone)
        if hits is None:
            out.append(_check(f"Blocklist {zone}", UNKNOWN, f"not looked up; check by hand at {MANUAL_LOOKUP[zone]}"))
        elif not hits:
            out.append(_check(f"Blocklist {zone}", OK, "not listed"))
        elif any(REFUSED[zone](ip) for ip in hits):
            out.append(_check(f"Blocklist {zone}", UNKNOWN,
                              f"the list refused the query (common through public DNS); check by hand at {MANUAL_LOOKUP[zone]}"))
        else:
            out.append(_check(f"Blocklist {zone}", FAIL, f"LISTED ({', '.join(hits)})",
                              f"Stop sending and request delisting at {MANUAL_LOOKUP[zone]}."))
    return out


def _age(registered_on, today):
    if not registered_on:
        return _check("Domain age", UNKNOWN, "registration date not looked up")
    days = (today - date.fromisoformat(registered_on[:10])).days
    if days < MIN_DOMAIN_AGE_DAYS:
        return _check("Domain age", FAIL, f"{days} days old: brand-new domains are distrusted",
                      "Do not cold email from this domain yet.")
    if days < GOOD_DOMAIN_AGE_DAYS:
        return _check("Domain age", WARN, f"{days} days old: still young", "Keep the daily cap low for now.")
    return _check("Domain age", OK, f"{days} days old")


def deliverability(inp: dict) -> dict:
    """Input: domain, mx (hosts), spf_txt and dmarc_txt (TXT strings), dkim ({selector: [TXT]}),
    blocklists ({zone: [A records]}), registered_on (YYYY-MM-DD), warmup_start_date (optional). Null = not looked up."""
    domain = inp["domain"].strip().lower()
    today = now_ist(inp.get("now")).date()
    start = inp.get("warmup_start_date")
    warmup_days = (today - date.fromisoformat(start)).days if start else None
    checks = [_mx(domain, inp.get("mx")), _spf(domain, inp.get("spf_txt")), _dkim(domain, inp.get("dkim")),
              _dmarc(domain, inp.get("dmarc_txt"), warmup_days), *_blocklists(domain, inp.get("blocklists")),
              _age(inp.get("registered_on"), today)]
    statuses = {c["status"] for c in checks}
    verdict = FAIL if FAIL in statuses else WARN if statuses & {WARN, UNKNOWN} else OK
    return {"verdict": verdict, "checks": checks}
