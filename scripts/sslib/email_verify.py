"""Email address grading: learn the company's address pattern, then give every address an honest status.

Idea and pattern rules adapted from Sellbird's email_finder.py (pattern-first, verify-once). This version makes no
network calls: the run passes the domain's MX hosts (from nslookup) and the addresses it already knows at the domain
(other Apollo-verified contacts, addresses printed on the company's own site).

Statuses: verified (safe to write to), risky (Apollo says verified but the evidence disagrees), guess (built from the
pattern, never written to), invalid (never written to). check-contacts only lets `verified` through.
"""
import re

PATTERNS = {  # name -> builder(first, last); ordered by how common they are
    "{f}.{l}": lambda f, l: f"{f}.{l}",
    "{f}{l}": lambda f, l: f"{f}{l}",
    "{fi}{l}": lambda f, l: f"{f[0]}{l}",
    "{f}": lambda f, l: f,
    "{fi}.{l}": lambda f, l: f"{f[0]}.{l}",
    "{f}_{l}": lambda f, l: f"{f}_{l}",
    "{l}": lambda f, l: l,
    "{l}.{f}": lambda f, l: f"{l}.{f}",
    "{f}-{l}": lambda f, l: f"{f}-{l}",
    "{l}{fi}": lambda f, l: f"{l}{f[0]}",
}
DEFAULT_PATTERN = "{f}.{l}"
STRONG = 0.9  # pattern confidence at which an address that does not fit it is doubted

ROLE_LOCALS = frozenset("""
info office contact contactus hello hi team admin administrator support help sales service services enquiries enquiry
inquiries inquiry billing accounts accounting invoices payments orders careers career jobs job hr recruiting
recruitment hiring talent employment apply marketing media press pr news newsletter webmaster postmaster hostmaster
abuse noreply no-reply donotreply reception frontdesk customerservice customercare care mail email general main
legal privacy compliance security it tech feedback
""".split())

_APOLLO_BAD = {"invalid", "bounced", "unavailable"}


def _part(value: str | None) -> str:
    return re.sub(r"[^a-z]", "", (value or "").lower())


def _domain(value: str | None) -> str:
    d = re.sub(r"^https?://", "", (value or "").strip().lower()).split("/")[0]
    return d[4:] if d.startswith("www.") else d.rstrip(".")


def build(pattern: str, first: str, last: str, domain: str) -> str:
    f, l, d = _part(first), _part(last), _domain(domain)
    if not (f and l and d and pattern in PATTERNS):
        return ""
    return f"{PATTERNS[pattern](f, l)}@{d}"


def pattern_of(email: str, first: str, last: str) -> str | None:
    """Which pattern produced this address for this person, or None."""
    local = (email or "").strip().lower().partition("@")[0]
    f, l = _part(first), _part(last)
    if not (local and f and l):
        return None
    return next((name for name, fn in PATTERNS.items() if fn(f, l) == local), None)


def _loose_pattern(local: str) -> str | None:
    """The pattern an address shows without a known owner: j.smith -> {fi}.{l}, john.smith -> {f}.{l}."""
    if not local or local in ROLE_LOCALS or any(ch.isdigit() for ch in local):
        return None
    m = re.fullmatch(r"([a-z]+)([._-])([a-z]+)", local)
    if not m:
        return None  # a dotless address alone is ambiguous (kmorrow: K. Morrow or Kmorrow?)
    first, sep, last = m.groups()
    if sep == "." and len(first) == 1 and len(last) >= 2:
        return "{fi}.{l}"
    if len(first) >= 2 and len(last) >= 2 and first not in ROLE_LOCALS and last not in ROLE_LOCALS:
        return {".": "{f}.{l}", "_": "{f}_{l}", "-": "{f}-{l}"}[sep]
    return None


def learn_pattern(domain: str, known: list[dict], site_addresses: list[str]) -> tuple[str, float, str]:
    """(pattern, confidence, source) from addresses at this domain.

    `known` are addresses tied to a named person (other verified contacts); they are the strong evidence.
    `site_addresses` are addresses printed on the company's own pages with no owner; they only show a format.
    """
    d = _domain(domain)
    tied: dict[str, int] = {}
    for k in known or []:
        email = (k.get("email") or "").strip().lower()
        local, _, at = email.partition("@")
        if at != d or local in ROLE_LOCALS:
            continue
        p = pattern_of(email, k.get("first_name"), k.get("last_name"))
        if p:
            tied[p] = tied.get(p, 0) + 1
    if tied:
        p = max(tied, key=lambda name: (tied[name], -list(PATTERNS).index(name)))
        return p, (0.95 if tied[p] >= 2 else STRONG), "known_contacts"
    loose: dict[str, int] = {}
    for email in site_addresses or []:
        local, _, at = (email or "").strip().lower().partition("@")
        if at == d and (p := _loose_pattern(local)):
            loose[p] = loose.get(p, 0) + 1
    if loose:
        p = max(loose, key=lambda name: (loose[name], -list(PATTERNS).index(name)))
        return p, min(0.55 + 0.05 * loose[p], 0.7), "site_addresses"
    return DEFAULT_PATTERN, 0.3, "default"


def classify_mx(host: str | None) -> str:
    """Which kind of mail host a domain uses: google, microsoft, gateway, other or none."""
    h = (host or "").lower()
    if not h:
        return "none"
    if "google" in h or "aspmx.l" in h:
        return "google"
    if "outlook" in h or "microsoft" in h:
        return "microsoft"
    if any(g in h for g in ("pphosted", "mimecast", "barracuda", "proofpoint", "messagelabs", "cisco", "fortinet",
                            "trendmicro")):
        return "gateway"
    return "other"


def email_verify(inp: dict) -> dict:
    """Grade one contact's address. Input:
    email (may be empty), email_status (Apollo's), first_name, last_name, domain (the company's),
    mx_hosts (list from nslookup; [] = looked up and none; omitted/null = not looked up),
    known (other people at the domain: [{email, first_name, last_name}]), site_addresses ([emails]).
    """
    domain = _domain(inp["domain"])
    first, last = inp.get("first_name") or "", inp.get("last_name") or ""
    email = (inp.get("email") or "").strip().lower()
    apollo = (inp.get("email_status") or "").strip().lower()
    mx_hosts = inp.get("mx_hosts")
    pattern, confidence, source = learn_pattern(
        domain, [k for k in inp.get("known") or [] if (k.get("email") or "").strip().lower() != email],
        inp.get("site_addresses") or [])
    out = {"email": email or None, "pattern": pattern, "pattern_confidence": confidence, "pattern_source": source,
           "mx_type": classify_mx(mx_hosts[0]) if mx_hosts else ("none" if mx_hosts == [] else "unknown"),
           "suggested": build(pattern, first, last, domain) or None, "reasons": []}

    def verdict(status: str, *reasons: str) -> dict:
        return {**out, "status": status, "sendable": status == "verified", "reasons": list(reasons)}

    if mx_hosts == []:
        return verdict("invalid", "domain_has_no_mx")
    if not email:
        return verdict("guess" if out["suggested"] else "invalid", "no_address_from_apollo")
    local, _, at = email.partition("@")
    if not local or not (at == domain or at.endswith("." + domain)):
        return verdict("invalid", "off_company_domain")
    if local in ROLE_LOCALS:
        return verdict("invalid", "role_mailbox")
    if apollo in _APOLLO_BAD:
        return verdict("invalid", f"apollo_{apollo.replace(' ', '_')}")
    if apollo != "verified":
        return verdict("guess", "apollo_not_verified")
    fits = pattern_of(email, first, last)
    if confidence >= STRONG and fits != pattern:
        return verdict("risky", "does_not_fit_company_pattern")
    if mx_hosts is None:
        return verdict("verified", "mx_not_checked")
    return verdict("verified")
