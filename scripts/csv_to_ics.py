"""Turn the master menu CSV into one .ics file per calendar for Finalsite import.

Usage: python3 -I csv_to_ics.py menus-2026-11.csv OUT_DIR
"""
import csv, os, re, sys
from collections import defaultdict
from datetime import date, timedelta

# CSV calendar name -> Finalsite calendar title
CAL_TITLES = {
    "Menu: UPA Ellen Thompson Elementary": "UPA-ET Menu",
    "Menu: UPA Mark Murray Elementary": "UPA-MM Menu",
    "Menu: UPA Middle School": "UPA-Middle Menu",
    "Menu: UPA High School": "UPA-High Menu",
    "Menu: UPSM Elementary": "UPSM Elem Menu",
    "Menu: UPSM Middle School": "UPSM Middle Menu",
    "Menu: UPSM High School": "UPSM High Menu",
    "Menu: UPAD Elementary": "UPAD Elem Menu",
    "Menu: UPAD Middle and High School": "UPAD MS-HS Menu",
}


def esc(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line):
    """Fold lines longer than 75 bytes, per the iCal spec."""
    out, b = [], line.encode("utf-8")
    while len(b) > 75:
        cut = 75 if not out else 74
        while (b[cut] & 0xC0) == 0x80:  # don't split a UTF-8 character
            cut -= 1
        out.append(b[:cut].decode("utf-8"))
        b = b[cut:]
    out.append(b.decode("utf-8"))
    return "\r\n ".join(out)


def slug_for(title):
    return re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()


def write_feed(title, rows, path, stamp="20261113T000000Z"):
    """rows: dicts with Date (YYYY-MM-DD), Title, Description. Writes one .ics file."""
    slug = slug_for(title)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Luminate Agency//U Prep Menus//EN",
             "CALSCALE:GREGORIAN", f"X-WR-CALNAME:{esc(title)}"]
    for r in rows:
        d = date.fromisoformat(r["Date"])
        lines += [
            "BEGIN:VEVENT",
            f"UID:{slug}-{d:%Y%m%d}@uprepschools.com",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{d:%Y%m%d}",
            f"DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{esc(r['Title'])}",
            f"DESCRIPTION:{esc(r['Description'])}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\r\n".join(fold(l) for l in lines) + "\r\n")


def main():
    src, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    by_cal = defaultdict(list)
    with open(src, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            by_cal[r["Calendar"]].append(r)
    for cal, rows in by_cal.items():
        title = CAL_TITLES.get(cal, cal)
        month = rows[0]["Date"][:7]
        path = os.path.join(out_dir, f"{slug_for(title)}-{month}.ics")
        write_feed(title, rows, path)
        print(f"{path}: {len(rows)} events")


if __name__ == "__main__":
    main()
