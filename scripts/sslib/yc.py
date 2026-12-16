"""YC companies with an India presence (config/yc-companies.json): which of them the yc campaign may research today.

The list names companies only. Each one still has to show a fresh, hireable role (role-check) and a verified buyer email
(Apollo, then check-contacts) before anyone there is written to, as for any searched lead. Founder names are hints for
the contact search, never a contact by themselves.
"""
import json

from .config import config_dir, rows, settings


def _norm(value) -> str:
    return str(value or "").strip().lower()


def _under(domain: str, parent: str) -> bool:
    return bool(domain and parent) and (domain == parent or domain.endswith("." + parent))


def _load() -> list[dict]:
    path = config_dir() / "yc-companies.json"
    return json.loads(path.read_text(encoding="utf-8")).get("companies", []) if path.exists() else []


def yc_companies(inp: dict) -> dict:
    limit = int(inp.get("limit", 10))
    skip = {_norm(d) for d in inp.get("skip_domains") or []} - {""}
    blocked = ({_norm(r.get("domain")) for r in rows("already-contacted.csv")}
               | {_norm(r.get("value")).rpartition("@")[2] for r in rows("do-not-contact.csv")}
               | {_norm(d) for d in settings().get("exclude_domains", [])}) - {""}
    targets = {_norm(c) for c in settings().get("target_cities", [])}
    fresh, skipped = [], []
    for c in _load():
        domain = _norm(c.get("domain"))
        if any(_under(domain, s) for s in skip):
            skipped.append({"domain": domain, "reason": "already_in_mailbox"})
        elif any(_under(domain, b) for b in blocked):
            skipped.append({"domain": domain, "reason": "already_contacted_or_blocked"})
        else:
            fresh.append({**c, "in_target_city": any(_norm(city) in targets for city in c.get("cities") or [])})
    # Hiring on YC first, then a target city, then the biggest teams (most roles to fill).
    fresh.sort(key=lambda c: (not c.get("hiring_on_yc"), not c["in_target_city"], -(c.get("team_size") or 0)))
    return {"candidates": fresh[:max(limit, 0)], "skipped": skipped, "remaining": len(fresh), "total": len(fresh) + len(skipped)}
