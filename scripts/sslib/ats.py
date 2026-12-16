"""Open roles from the public JSON feed a company's job board publishes (Greenhouse, Lever, Ashby, Workable).

Adapted from Sellbird's collectors/ats.py. The feed is what the hosted board renders, so it is the authoritative
answer to "is this role still listed, and since when". Which board a company uses comes only from links on the
company's OWN careers page (`detect`), never from guessing a token: a guessed token that exists is someone else's.
urllib only, like apollo.py.
"""
import json
import re
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import quote, unquote

from .netblock import blocked_host

MAX_FEED_BYTES = 8 * 1024 * 1024
MANY_BOARDS = 3  # a page linking this many boards, none named like the company, is an agency or VC page
_S = r"\\?/"
_TOKEN = r"([A-Za-z0-9][A-Za-z0-9_.%-]*)"
_BOARD_RES = (
    ("greenhouse", re.compile(rf"(?:job-)?boards\.greenhouse\.io{_S}embed{_S}job_(?:board|app)(?:{_S}js)?\?"
                              r"(?:[^\"'\s<>]*?&(?:amp;)?)?for=([A-Za-z0-9_-]+)", re.I)),
    ("greenhouse", re.compile(rf"boards-api\.greenhouse\.io{_S}v1{_S}boards{_S}([A-Za-z0-9_-]+)", re.I)),
    ("greenhouse", re.compile(rf"(?<![\w.@-])(?:job-)?boards\.greenhouse\.io{_S}([A-Za-z0-9_-]+)", re.I)),
    ("lever", re.compile(rf"(?<![\w.@-])jobs\.lever\.co{_S}{_TOKEN}", re.I)),
    ("lever", re.compile(rf"(?<![\w.@-])api\.lever\.co{_S}v0{_S}postings{_S}{_TOKEN}", re.I)),
    ("lever_eu", re.compile(rf"(?<![\w.@-])jobs\.eu\.lever\.co{_S}{_TOKEN}", re.I)),
    ("ashby", re.compile(rf"(?<![\w.@-])jobs\.ashbyhq\.com{_S}{_TOKEN}", re.I)),
    ("ashby", re.compile(rf"api\.ashbyhq\.com{_S}posting-api{_S}job-board{_S}{_TOKEN}", re.I)),
    ("workable", re.compile(rf"apply\.workable\.com{_S}api{_S}v1{_S}widget{_S}accounts{_S}([A-Za-z0-9_-]+)", re.I)),
    ("workable", re.compile(rf"(?<![\w.@-])apply\.workable\.com{_S}([A-Za-z0-9_-]+)", re.I)),
)
_NOT_TOKENS = frozenset("embed api j v0 v1 jobs job job_board posting-api www apply app help resources careers static "
                        "assets cdn widget accounts blog login signin".split())
_ASSET = re.compile(r"\.(js|mjs|css|json|png|jpe?g|svg|gif|ico|webp|woff2?|map)$", re.I)
FEEDS = {"greenhouse": "https://boards-api.greenhouse.io/v1/boards/{t}/departments",
         "lever": "https://api.lever.co/v0/postings/{t}?mode=json",
         "lever_eu": "https://api.eu.lever.co/v0/postings/{t}?mode=json",
         "ashby": "https://api.ashbyhq.com/posting-api/job-board/{t}",
         "workable": "https://apply.workable.com/api/v1/widget/accounts/{t}"}
BOARD_PAGES = {"greenhouse": "https://boards.greenhouse.io/{t}", "lever": "https://jobs.lever.co/{t}",
               "lever_eu": "https://jobs.eu.lever.co/{t}", "ashby": "https://jobs.ashbyhq.com/{t}",
               "workable": "https://apply.workable.com/{t}/"}


class AtsError(Exception):
    pass


def _alnum(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def detect(text: str, domain: str = "") -> dict | None:
    """The job board a careers page links to or embeds: {ats, token, board_url}, or None."""
    found: Counter = Counter()
    first: dict = {}
    for ats, rx in _BOARD_RES:
        for m in rx.finditer(text or ""):
            token = unquote(m.group(1)).strip(".").strip()
            if not token or token.lower() in _NOT_TOKENS or _ASSET.search(token):
                continue
            found[(ats, token)] += 1
            first.setdefault((ats, token), m.start())
    if not found:
        return None
    name = _alnum((domain or "").split(".")[0])

    def named_like_them(board) -> bool:
        token = _alnum(board[1])
        return len(name) >= 3 and len(token) >= 3 and (name in token or token in name)

    best = max(found, key=lambda b: (named_like_them(b), found[b], -first[b]))
    if not named_like_them(best) and len(found) >= MANY_BOARDS:
        return None
    ats, token = best
    return {"ats": ats, "token": token, "board_url": BOARD_PAGES[ats].format(t=quote(token, safe=""))}


def _s(value) -> str:
    return re.sub(r"\s+", " ", value).strip() if isinstance(value, str) else ""


def _day(value) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
        try:
            return datetime.fromtimestamp(value / 1000, tz=timezone.utc).date().isoformat()
        except (OverflowError, OSError, ValueError):
            return ""
    text = _s(value)
    return text[:10] if re.match(r"\d{4}-\d{2}-\d{2}", text) else ""


def _posting(title, department="", location="", posted="", url=""):
    return {"title": title, "department": department, "location": location, "posted_at": posted or None, "url": url}


def _greenhouse(payload):
    out, seen = [], set()
    depts = payload.get("departments") if isinstance(payload, dict) else None
    for dept in depts if isinstance(depts, list) else []:
        if not isinstance(dept, dict) or not isinstance(dept.get("jobs"), list):
            continue
        name = "" if _s(dept.get("name")).lower() == "no department" else _s(dept.get("name"))
        for job in dept["jobs"]:
            if not isinstance(job, dict) or not _s(job.get("title")):
                continue
            key = job.get("id") or job.get("absolute_url") or job.get("title")
            if key in seen:
                continue
            seen.add(key)
            loc = job.get("location")
            out.append(_posting(_s(job["title"]), name, _s(loc.get("name")) if isinstance(loc, dict) else "",
                                _day(job.get("first_published")) or _day(job.get("updated_at")), _s(job.get("absolute_url"))))
    return out


def _lever(payload):
    out = []
    for job in payload if isinstance(payload, list) else []:
        if not isinstance(job, dict) or not _s(job.get("text")):
            continue
        cats = job.get("categories") if isinstance(job.get("categories"), dict) else {}
        out.append(_posting(_s(job["text"]), _s(cats.get("department")) or _s(cats.get("team")),
                            _s(cats.get("location")), _day(job.get("createdAt")), _s(job.get("hostedUrl"))))
    return out


def _ashby(payload):
    jobs = payload.get("jobs") if isinstance(payload, dict) else None
    return [_posting(_s(j["title"]), _s(j.get("department")), _s(j.get("location")), _day(j.get("publishedAt")),
                     _s(j.get("jobUrl")))
            for j in (jobs if isinstance(jobs, list) else [])
            if isinstance(j, dict) and _s(j.get("title")) and j.get("isListed") is not False]


def _workable(payload):
    out = []
    jobs = payload.get("jobs") if isinstance(payload, dict) else None
    for j in jobs if isinstance(jobs, list) else []:
        if not isinstance(j, dict) or not _s(j.get("title")):
            continue
        place = ", ".join(p for p in (_s(j.get(k)) for k in ("city", "state", "country")) if p)
        out.append(_posting(_s(j["title"]), _s(j.get("department")), place or ("Remote" if j.get("telecommuting") else ""),
                            _day(j.get("published_on")) or _day(j.get("created_at")), _s(j.get("url")) or _s(j.get("shortlink"))))
    return out


PARSERS = {"greenhouse": _greenhouse, "lever": _lever, "lever_eu": _lever, "ashby": _ashby, "workable": _workable}

_FILLER = frozenset({"of", "the", "and", "for", "a", "an", "&", "to", "-"})
_EQUIVALENT = tuple((re.compile(p, re.I), r) for p, r in (
    (r"\bvice[\s-]+president\b", "vp"), (r"\bsr\b\.?", "senior"), (r"\bjr\b\.?", "junior"),
    (r"\bfront[\s-]+end\b", "frontend"), (r"\bback[\s-]+end\b", "backend"), (r"\bfull[\s-]+stack\b", "fullstack"),
    (r"\bbusiness development representative\b", "bdr"), (r"\bsales development representative\b", "sdr")))
_REPORTS_TO = re.compile(r"\s+to\s+(?:the\s+|our\s+)?\S.*$", re.I)  # "Executive Assistant to the CEO" is not a CEO role


def _words(text: str) -> set[str]:
    for rx, rep in _EQUIVALENT:
        text = rx.sub(rep, text)
    return set(re.findall(r"[a-z0-9+#]+", text.lower())) - _FILLER


def title_matches(wanted: str, title: str) -> bool:
    """Every word of the wanted title appears in the posting's title, in any order."""
    w = _words(wanted)
    return bool(w) and w <= _words(_REPORTS_TO.sub("", title))


def _fetch(ats: str, token: str):
    if ats not in FEEDS:
        raise ValueError(f"unknown ats: {ats}")
    url = FEEDS[ats].format(t=quote(token, safe=""))
    host = url.split("/")[2]
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "stellaspire-outreach"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read(MAX_FEED_BYTES + 1)
    except urllib.error.HTTPError as exc:
        if code := blocked_host(exc, host):
            raise AtsError(code) from exc
        if exc.code == 404:
            raise AtsError("ats_board_not_found") from exc
        raise AtsError(f"ats_http_{exc.code}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AtsError("ats_unreachable") from exc
    if len(body) > MAX_FEED_BYTES:
        raise AtsError("ats_board_too_large")
    try:
        return json.loads(body)
    except (ValueError, RecursionError) as exc:
        raise AtsError("ats_invalid_response") from exc


def ats(inp: dict) -> dict:
    """detect: {text, domain} -> {board}. read: {ats, token, title?} -> every posting, and the ones matching title.

    For `read`, a title with no match on a readable board means the role is no longer listed (status closed).
    """
    action = inp["action"]
    if action == "detect":
        return {"board": detect(inp["text"], inp.get("domain") or "")}
    if action == "read":
        postings = PARSERS[inp["ats"]](_fetch(inp["ats"], inp["token"])) if inp["ats"] in PARSERS else None
        if postings is None:
            raise ValueError(f"unknown ats: {inp['ats']}")
        out = {"board_url": BOARD_PAGES[inp["ats"]].format(t=quote(inp["token"], safe="")),
               "count": len(postings), "postings": postings}
        if title := (inp.get("title") or "").strip():
            matches = [p for p in postings if title_matches(title, p["title"])]
            out.update(matches=matches, status="active" if matches else "closed")
        return out
    raise ValueError(f"unknown ats action: {action}")
