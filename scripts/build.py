"""Monthly menu build. Reads PDFs in inbox/, saves parsed data, applies swaps.csv,
checks the result, then writes feeds and fixed-name PDFs into public/.

Usage: python3 -I scripts/build.py [--summary FILE]
Exit code 1 means a check failed. Nothing is written to public/, data/ or archive/ in that case.
"""
import csv, glob, json, os, re, shutil, sys
from collections import defaultdict
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import pdfplumber
import parse_menus as pm
import csv_to_ics as ci

INBOX = os.path.join(ROOT, "inbox")
DATA = os.path.join(ROOT, "data")
PUBLIC = os.path.join(ROOT, "public")
ARCHIVE = os.path.join(ROOT, "archive")
SWAPS = os.path.join(ROOT, "swaps.csv")

# Other UPA High buildings. Their menus match UPABlu, so we skip them on purpose.
SKIP_KEYS = ("UPAGrn", "UPAPrpl", "UPAYel")
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
MONTH_RE = re.compile(r"\b(" + "|".join(MONTHS) + r")[,\s]+(\d{4})\b")
MEAL_SLUG = {"Breakfast": "breakfast", "Lunch": "lunch", "Dinner": "supper"}
SLUG_MEAL = {"breakfast": "Breakfast", "lunch": "Lunch", "supper": "Dinner", "dinner": "Dinner"}


class Fail(Exception):
    pass


def school_slug(school):
    """'Menu: UPA Ellen Thompson Elementary' -> 'upa-et'."""
    return ci.slug_for(ci.CAL_TITLES[school]).removesuffix("-menu")


def copy_number(path):
    """'file (2).pdf' counts as copy 2. Plain file counts as 1."""
    m = re.search(r"\((\d+)\)\.pdf$", path, re.I)
    return int(m.group(1)) if m else 1


def month_key(y, m):
    return f"{y}-{m:02d}"


def pdf_month(path):
    text = pdfplumber.open(path).pages[0].extract_text() or ""
    m = MONTH_RE.search(text)
    if not m:
        raise Fail(f"{os.path.basename(path)}: could not find a month and year (like 'December, 2026') on page 1.")
    return int(m.group(2)), MONTHS.index(m.group(1)) + 1


def read_inbox(warnings):
    """Returns (best, all_files). best: (ym, slug, meal) -> (path, recs)."""
    found = {}
    all_files = []
    for path in sorted(glob.glob(os.path.join(INBOX, "*"))):
        name = os.path.basename(path)
        if name.startswith(".") or os.path.isdir(path):
            continue
        if not name.lower().endswith(".pdf"):
            warnings.append(f"Ignored {name}: not a PDF.")
            continue
        if any(k in name for k in SKIP_KEYS):
            warnings.append(f"Skipped {name}: matches UPA High, on purpose.")
            all_files.append((path, None))
            continue
        try:
            year, month = pdf_month(path)
            recs = pm.parse(path, year, month)
        except SystemExit as e:
            raise Fail(str(e))
        except Fail:
            raise
        except Exception as e:
            raise Fail(f"{name}: could not read this PDF ({type(e).__name__}: {e}).")
        if not recs:
            raise Fail(f"{name}: no menu days found.")
        ym = month_key(year, month)
        key = (ym, school_slug(recs[0]["school"]), recs[0]["meal"])
        all_files.append((path, ym))
        if key in found:
            old = found[key][0]
            newer = max((copy_number(old), os.path.getmtime(old)), (copy_number(path), os.path.getmtime(path)))
            keep = path if newer == (copy_number(path), os.path.getmtime(path)) else old
            warnings.append(f"Two files for {key[1]} {MEAL_SLUG[key[2]]} {ym}: {os.path.basename(old)} and {name}. Used {os.path.basename(keep)}.")
            if keep == old:
                continue
        found[key] = (path, recs)
    return found, all_files


def load_store():
    store = {}
    for p in glob.glob(os.path.join(DATA, "*", "*.json")):
        ym = os.path.basename(os.path.dirname(p))
        slug, meal = os.path.basename(p)[:-5].rsplit("-", 1)
        with open(p, encoding="utf-8") as f:
            store[(ym, slug, SLUG_MEAL[meal])] = json.load(f)
    return store


def apply_swaps(store, warnings):
    """swaps.csv columns: date, school, meal, old item, new item, note. Works on a copy."""
    swapped = json.loads(json.dumps({"|".join(k): v for k, v in store.items()}))
    out = {tuple(k.split("|")): v for k, v in swapped.items()}
    applied = 0
    if not os.path.exists(SWAPS):
        return out, applied
    with open(SWAPS, encoding="utf-8", newline="") as f:
        for n, r in enumerate(csv.DictReader(f), start=2):
            r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
            if not r.get("date") and not r.get("old item"):
                continue
            date, sch, meal = r.get("date", ""), r.get("school", "").lower(), r.get("meal", "").lower()
            old, new = r.get("old item", ""), r.get("new item", "")
            if meal not in SLUG_MEAL or not date or not old or not new:
                warnings.append(f"swaps.csv line {n}: needs date, school, meal (breakfast, lunch or supper), old item and new item.")
                continue
            hit = False
            for (ym, slug, m), recs in out.items():
                if m != SLUG_MEAL[meal] or not date.startswith(ym) or not (slug == sch or slug.startswith(sch + "-") or sch in ("all", "")):
                    continue
                for rec in recs:
                    if rec["date"] != date:
                        continue
                    if rec["entree"].lower() == old.lower():
                        rec["entree"] = new; hit = True
                    for field in ("options", "sides"):
                        for i, item in enumerate(rec[field]):
                            if item.lower() == old.lower():
                                rec[field][i] = new; hit = True
            if hit:
                applied += 1
            else:
                warnings.append(f"swaps.csv line {n}: did not find '{old}' for {sch} {meal} on {date}. Check the spelling.")
    return out, applied


def rows_for(store, months):
    by_cal = defaultdict(list)
    for ym in months:
        data = defaultdict(dict)
        for (m, slug, meal), recs in store.items():
            if m != ym:
                continue
            for r in recs:
                data[(r["school"], r["date"])][r["meal"]] = r
        for row in pm.build_rows(data):
            by_cal[row[0]].append({"Date": row[1], "Title": row[3], "Description": row[4]})
    return by_cal


def window(months):
    """Last month, this month, and anything newer."""
    newest = max(months)
    y, m = int(newest[:4]), int(newest[5:])
    prev = month_key(y - 1, 12) if m == 1 else month_key(y, m - 1)
    return sorted(x for x in set(months) if x >= prev)


def is_school_day(t):
    return not t["Title"].startswith("No School")


def check(by_cal, touched, store, warnings):
    problems = []
    for cal in ci.CAL_TITLES:
        rows = by_cal.get(cal, [])
        for ym in touched:
            days = [r for r in rows if r["Date"].startswith(ym) and is_school_day(r)]
            if not days:
                problems.append(f"{ci.CAL_TITLES[cal]} has zero menu days in {ym}.")
            have = {m for (y, s, m) in store if y == ym and s == school_slug(cal)}
            for need in ("Breakfast", "Lunch"):
                if days and need not in have:
                    warnings.append(f"{ci.CAL_TITLES[cal]} {ym}: no {MEAL_SLUG[need]} PDF yet.")
        for r in rows:
            if is_school_day(r) and r["Title"].strip() in ("", "Menu", "Lunch:", "Breakfast:"):
                problems.append(f"{ci.CAL_TITLES[cal]} {r['Date']}: blank meal title ('{r['Title']}').")
    if problems:
        raise Fail("Checks failed. The old calendars are still live.\n- " + "\n- ".join(problems[:30]))


def main():
    summary_file = sys.argv[sys.argv.index("--summary") + 1] if "--summary" in sys.argv else None
    warnings, lines = [], []
    try:
        best, all_files = read_inbox(warnings)
        store = load_store()
        for key, (path, recs) in best.items():
            store[key] = recs
        if not store:
            raise Fail("No menu data yet. Drop PDFs into the inbox folder.")
        touched = sorted({k[0] for k in best}) or [max(k[0] for k in store)]
        swapped, applied = apply_swaps(store, warnings)
        months = window([k[0] for k in store])
        by_cal = rows_for(swapped, months)
        check(by_cal, touched, swapped, warnings)
    except Fail as e:
        msg = f"## Menu run FAILED\n\n{e}\n"
        print(msg, file=sys.stderr)
        if summary_file:
            open(summary_file, "w", encoding="utf-8").write(msg)
        return 1

    # All checks passed. Now write.
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    os.makedirs(os.path.join(PUBLIC, "feeds"), exist_ok=True)
    os.makedirs(os.path.join(PUBLIC, "pdf"), exist_ok=True)
    for (ym, slug, meal), (path, recs) in best.items():
        d = os.path.join(DATA, ym)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, f"{slug}-{MEAL_SLUG[meal]}.json"), "w", encoding="utf-8") as f:
            json.dump(recs, f, ensure_ascii=False, indent=1)
        # Fixed PDF name points at the newest month we hold for this school and meal.
        newest = max(k[0] for k in store if k[1] == slug and k[2] == meal)
        if ym == newest:
            shutil.copyfile(path, os.path.join(PUBLIC, "pdf", f"{slug}-{MEAL_SLUG[meal]}.pdf"))
    for path, ym in all_files:
        if ym:
            os.makedirs(os.path.join(ARCHIVE, ym), exist_ok=True)
            shutil.move(path, os.path.join(ARCHIVE, ym, os.path.basename(path)))
        else:
            os.makedirs(os.path.join(ARCHIVE, "skipped"), exist_ok=True)
            shutil.move(path, os.path.join(ARCHIVE, "skipped", os.path.basename(path)))
    lines.append(f"## Menus updated: {', '.join(months)}\n")
    lines.append("| Calendar | School days | No school days | Feed |")
    lines.append("|---|---|---|---|")
    for cal, title in ci.CAL_TITLES.items():
        rows = sorted((r for r in by_cal.get(cal, [])), key=lambda r: r["Date"])
        slug = ci.slug_for(title)
        ci.write_feed(title, rows, os.path.join(PUBLIC, "feeds", f"{slug}.ics"), stamp)
        sd = sum(is_school_day(r) for r in rows)
        lines.append(f"| {title} | {sd} | {len(rows) - sd} | feeds/{slug}.ics |")
    lines.append(f"\nPDFs read: {len(best)}. Swaps applied: {applied}.")
    if warnings:
        lines.append("\n### Warnings\n" + "\n".join(f"- {w}" for w in warnings))
    write_index()
    text = "\n".join(lines) + "\n"
    print(text)
    if summary_file:
        open(summary_file, "w", encoding="utf-8").write(text)
    return 0


def write_index():
    feeds = sorted(os.listdir(os.path.join(PUBLIC, "feeds")))
    pdfs = sorted(os.listdir(os.path.join(PUBLIC, "pdf")))
    li = lambda folder, names: "\n".join(f'<li><a href="{folder}/{n}">{folder}/{n}</a></li>' for n in names)
    with open(os.path.join(PUBLIC, "index.html"), "w", encoding="utf-8") as f:
        f.write(f"<!doctype html><meta charset=utf-8><title>U Prep menus</title>"
                f"<h1>U Prep menu feeds and PDFs</h1><h2>Calendar feeds</h2><ul>{li('feeds', feeds)}</ul>"
                f"<h2>Printable PDFs</h2><ul>{li('pdf', pdfs)}</ul>\n")


if __name__ == "__main__":
    sys.exit(main())
