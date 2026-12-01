"""Turn Variety Food Services monthly menu PDFs into one CSV for Finalsite calendar import.

Usage: python3 -I parse_menus.py OUT.csv YEAR MONTH PDF [PDF ...]
Each PDF is one school + one meal (Breakfast or Lunch), read from the PDF title line.
"""
import csv, re, sys
from collections import defaultdict
import pdfplumber

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
CAL_RE = re.compile(r"^\d+:\d+:\d+$")
END_RE = re.compile(r"\(\s*\d+\s*\)$")


# Filename keyword -> Finalsite calendar name. Add UPAD rows when its PDFs are text based.
SCHOOLS = [
    ("UThomF1", "Menu: UPA Ellen Thompson Elementary"),
    ("UMurrF1", "Menu: UPA Mark Murray Elementary"),
    ("UPAms", "Menu: UPA Middle School"),
    ("UPABlu", "Menu: UPA High School"),
    ("Ellen Thomp", "Menu: UPA Ellen Thompson Elementary"),
    ("Mark Murray", "Menu: UPA Mark Murray Elementary"),
    ("UPA Middle", "Menu: UPA Middle School"),
    ("UPA High", "Menu: UPA High School"),
    ("UPSMElem", "Menu: UPSM Elementary"),
    ("UPSMMid", "Menu: UPSM Middle School"),
    ("UPSMHigh", "Menu: UPSM High School"),
    ("UPADelm", "Menu: UPAD Elementary"),
    ("UPADmshs", "Menu: UPAD Middle and High School"),
]
TRUNCATED = re.compile(r"(\b(w/|with|on|and|&)( WG| WW)?|\bWG|\bWW)$")


# Known cut-off names -> full name. Add to this list as new ones show up.
FIXES = {
    "WG Breaded Boneless Wings w/ Dinner": "WG Breaded Boneless Wings w/ Dinner Roll",
    "WG Chicken Nuggets w/ WG Dinner": "WG Chicken Nuggets w/ WG Dinner Roll",
}


def school_for(path):
    for key, name in SCHOOLS:
        if key in path:
            return name
    raise SystemExit(f"No school match for {path}. Add it to SCHOOLS.")


def lines_from(words):
    """Group words into lines by their top position."""
    rows = defaultdict(list)
    for w in words:
        rows[round(w["top"])].append(w)
    out = []
    for top in sorted(rows):
        ws = sorted(rows[top], key=lambda w: w["x0"])
        out.append((top, ws))
    return out


def clean(s):
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\(\s*\d+\s*\)", " ", s)   # drop carb counts like (29)
    s = s.replace("Dinne Roll", "Dinner Roll")
    return re.sub(r"\s+", " ", s).strip(" ,")


def parse(path, year, month):
    page = pdfplumber.open(path).pages[0]
    words = page.extract_words(extra_attrs=["size", "fontname"])
    head = {w["text"]: w for w in words if w["text"] in DAYS and w["size"] >= 11}
    # title line: big words at the top center
    title = " ".join(w["text"] for w in sorted(
        [w for w in words if w["top"] < 40 and 200 < w["x0"] < 600], key=lambda w: w["x0"]))
    meal = "Breakfast" if "Breakfast" in title else "Dinner" if "Dinner" in title else "Lunch"
    school = school_for(path)

    # column bounds: centers of day headers, cell width ~108
    centers = [head[d]["x0"] + (head[d]["x1"] - head[d]["x0"]) / 2 for d in DAYS]
    bounds = []
    for c in centers:
        bounds.append((c - 54, c + 54))
    grid_right = bounds[-1][1]

    def col_of(w):
        mid = (w["x0"] + w["x1"]) / 2
        for i, (a, b) in enumerate(bounds):
            if a <= mid < b:
                return i
        return None

    # date number row(s): small integers at left edge of a column, below header
    date_cells = []  # (col, top, daynum)
    for w in words:
        if w["top"] < 100 or w["x0"] > grid_right:
            continue
        c = col_of(w)
        if c is None:
            continue
        if re.fullmatch(r"\d{1,2}", w["text"]) and w["x0"] - bounds[c][0] < 14:
            date_cells.append((c, w["top"], int(w["text"])))
    # row tops: unique date row positions
    row_tops = sorted({round(t) for _, t, _ in date_cells})

    results = []
    for c, top, day in date_cells:
        rt = round(top)
        i = row_tops.index(rt)
        upper = (row_tops[i - 1] + 8) if i > 0 else 100
        cell = [w for w in words
                if col_of(w) == c and upper <= w["top"] < top + 6 and w["x0"] <= grid_right
                and w["top"] > 100]
        # Fonts change month to month, so sort words by size, weight and position, not font name.
        # Big bold words near the top of the cell are the main dish. Words just above the
        # date number are a day label (No School, Happy Holidays). Tiny words are sides.
        def is_num(w):
            return CAL_RE.match(w["text"]) or re.fullmatch(r"\d{1,2}", w["text"])
        def near_date(w):
            return w["top"] >= top - 24
        def is_entree(w):
            return (w["size"] >= 7.5 and "bold" in w["fontname"].lower()
                    and "helvetica" not in w["fontname"].lower() and not near_date(w) and not is_num(w))
        label_words = [w for w in cell if w["size"] >= 6.5 and not is_num(w) and not is_entree(w)]
        label = " ".join(w["text"] for w in sorted(label_words, key=lambda w: w["x0"]))
        entree_words = [w for w in cell if is_entree(w)]
        side_words = [w for w in cell if w["size"] < 6.5]
        entree = clean(" ".join(" ".join(x["text"] for x in ws) for _, ws in lines_from(entree_words)))
        # sides: join wrapped lines until one ends with (nn) or next starts with "or:"
        items, buf = [], ""
        for _, ws in lines_from(side_words):
            t = " ".join(x["text"] for x in ws)
            if t.startswith("or:") and buf:
                items.append(buf); buf = ""
            buf = (buf + " " + t).strip()
            if END_RE.search(t) or t.endswith(")"):
                items.append(buf); buf = ""
        if buf:
            items.append(buf)
        if meal == "Dinner":
            # supper menus list one item per line with no carb counts
            items = [" ".join(x["text"] for x in ws) for _, ws in lines_from(side_words)]
        items = [clean(x) for x in items if clean(x)]
        # a side with no carb count runs into the milk line: "Fresh Cantaloupe 1% White or..."
        split = []
        for x in items:
            i = x.find(" 1% White")
            split += [x[:i].strip(), x[i:].strip()] if i > 0 else [x]
        items = split
        # "Turkey Sausage" prints with no carb count, so it glues onto the next item
        fixed = []
        for x in items:
            if x.startswith("Turkey Sausage ") and len(x) > 15:
                fixed += ["Turkey Sausage", x[15:].strip()]
            else:
                fixed.append(x)
        items = fixed
        # Every served day prints a calorie line (e.g. 540:465:105). No calorie line means no
        # meal service, even if the template left a salad bar item in the box.
        has_cal = any(CAL_RE.match(w["text"]) for w in cell)
        no_school = "no school" in label.lower() or not has_cal
        entree = FIXES.get(entree, entree)
        # trim words left dangling when the PDF cuts off a long name
        while entree and TRUNCATED.search(entree):
            entree = TRUNCATED.sub("", entree).strip()
        results.append({
            "school": school, "meal": meal, "date": f"{year}-{month:02d}-{day:02d}",
            "entree": entree, "options": [x[3:].strip() for x in items if x.startswith("or:")],
            "sides": [x for x in items if not x.startswith("or:")],
            "label": label, "no_school": no_school,
        })
    return results


def build_rows(data):
    """data: (school, date) -> meal -> rec. Returns [calendar, date, all_day, title, description, note]."""
    rows = []
    for (school, date), meals in sorted(data.items()):
        note = next((m["label"] for m in meals.values() if m["label"]), "")
        has_food = any(m["entree"] for m in meals.values())
        if any(m["no_school"] for m in meals.values()) or not has_food:
            label = "No School" if not note or "no school" in note.lower() else f"No School: {note.strip('!')}"
            rows.append([school, date, "TRUE", label, "No school today. No meals served.", ""])
            continue
        lunch, bfast, supper = meals.get("Lunch"), meals.get("Breakfast"), meals.get("Dinner")
        title = f"Lunch: {lunch['entree']}" if lunch and lunch["entree"] else (
            f"Breakfast: {bfast['entree']}" if bfast else "Menu")
        # Short format: lunch name lives in the title; milk is noted once on the page
        def no_milk(items):
            return [x for x in items if "milk" not in x.lower() and not re.match(r"1% (white|chocolate)", x, re.I)]
        parts = []
        if bfast and bfast["entree"]:
            line = f"☀️ Breakfast: {bfast['entree']}"
            if bfast["options"]:
                line += " or " + " or ".join(bfast["options"])
            sides = no_milk(bfast["sides"])
            if sides:
                line += ", " + ", ".join(sides)
            parts.append(line)
        if lunch and lunch["entree"]:
            sides = no_milk(lunch["sides"])
            if sides:
                parts.append("🍽️ With lunch: " + ", ".join(sides))
            if lunch["options"]:
                parts.append("➕ Other lunch choices: " + ", ".join(lunch["options"]))
        if supper and supper["entree"]:
            sides = no_milk(supper["sides"])
            if sides:  # the main line just says "Bag Lunch" or "Dinner Bag", so list the food
                parts.append("🌙 After school supper: " + ", ".join(sides))
        rows.append([school, date, "TRUE", title, "\n".join(parts), note])
    return rows


def main():
    out, year, month, pdfs = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
    data = defaultdict(dict)  # (school, date) -> meal -> rec
    for p in pdfs:
        for r in parse(p, year, month):
            data[(r["school"], r["date"])][r["meal"]] = r
    rows = build_rows(data)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Calendar", "Date", "All Day", "Title", "Description", "Day Note"])
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to {out}")
    # one file per calendar, since Finalsite imports into one calendar at a time
    import os
    base = os.path.splitext(out)[0]
    for cal in sorted({r[0] for r in rows}):
        slug = re.sub(r"[^A-Za-z0-9]+", "-", cal.replace("Menu: ", "")).strip("-")
        with open(f"{base}-{slug}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Date", "All Day", "Title", "Description"])
            w.writerows([r[1], r[2], r[3], r[4]] for r in rows if r[0] == cal)


if __name__ == "__main__":
    main()
