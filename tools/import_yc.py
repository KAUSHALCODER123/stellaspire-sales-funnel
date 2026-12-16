"""Rebuild config/yc-companies.json from the "YC companies we can hire for" spreadsheet.

  python tools/import_yc.py path/to/yc-companies-we-can-hire-for.xlsx

Keeps only companies with an India presence: tab "Hiring now" rows whose "India presence" is Yes, and every row of tab
"India, not hiring now". The tab "Excluded" is ignored. Founder emails in the sheet are unverified, so they are not
copied: the daily run finds and verifies a buyer's email through Apollo like for any other lead. Needs openpyxl.
"""
import json
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from openpyxl import load_workbook

CONFIG = Path(__file__).resolve().parents[1] / "config"


def domain(website: str | None) -> str | None:
    if not website:
        return None
    host = urlparse(website if "//" in website else f"//{website}").hostname or ""
    host = host.lower().strip(".")
    return host[4:] if host.startswith("www.") else host or None


def split(value) -> list[str]:
    return [p.strip() for p in str(value or "").split(";") if p.strip() and p.strip().upper() != "TBD"]


def founders(names, links) -> list[dict]:
    names, links = split(names), split(links)
    out = []
    for i, name in enumerate(names):
        base, _, role = name.partition(" (")
        person = {"name": base.strip(), "title": role.rstrip(")") or None}
        # The sheet pairs LinkedIn links with founders by position only when both lists have the same length.
        person["linkedin_url"] = links[i] if len(links) == len(names) else None
        out.append(person)
    return out


def company(row: dict) -> dict | None:
    d = domain(row.get("Website"))
    if not d:
        return None
    cities = split(str(row.get("Target city") or "").replace(",", ";"))
    return {
        "name": row["Company"], "domain": d, "website": row.get("Website"),
        "cities": cities, "locations": row.get("Locations"),
        "industry": row.get("Industry"), "one_liner": row.get("One-liner"),
        "team_size": row.get("Team size") if isinstance(row.get("Team size"), int) else None,
        "hiring_on_yc": row.get("Hiring on YC") == "Yes", "yc_status": row.get("Status"), "batch": row.get("Batch"),
        "founders": founders(row.get("Founders"), row.get("Founder LinkedIn")), "yc_page": row.get("YC page"),
    }


def read(path: Path) -> list[dict]:
    wb = load_workbook(path, read_only=True, data_only=True)
    out, seen = [], set()
    for tab, keep in (("Hiring now", lambda r: r.get("India presence") == "Yes"), ("India, not hiring now", lambda r: True)):
        rows = wb[tab].iter_rows(values_only=True)
        header = next(rows)
        for values in rows:
            row = dict(zip(header, values))
            if not row.get("Company") or not keep(row):
                continue
            c = company(row)
            if c and c["domain"] not in seen:
                seen.add(c["domain"])
                out.append(c)
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    companies = read(Path(argv[1]))
    data = {"imported_on": date.today().isoformat(), "source": "YC directory, via the YC companies spreadsheet",
            "companies": companies}
    (CONFIG / "yc-companies.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(companies)} companies written to config/yc-companies.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
