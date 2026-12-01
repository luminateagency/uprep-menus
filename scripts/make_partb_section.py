"""Print the Printable Menus section of the nutrition page (Part B) with fixed PDF links.
Usage: python3 -I scripts/make_partb_section.py BASE_URL > docs/part-b-printable-menus-section.html
BASE_URL example: https://luminateagency.github.io/uprep-menus
"""
import sys
base = sys.argv[1].rstrip("/") + "/pdf/"
# district class, short code, full name, [(school heading, note, slug, label, has_supper)]
D = [
 ("", "UPA", "University Prep Academy", [
  ("UPA Ellen Thompson Elementary", "", "upa-et", "Ellen Thompson", True),
  ("UPA Mark Murray Elementary", "", "upa-mm", "Mark Murray", True),
  ("UPA Middle School", "", "upa-middle", "UPA Middle", False),
  ("UPA High School", "", "upa-high", "UPA High", False)]),
 (" un-upsm", "UPSM", "University Prep Science &amp; Math", [
  ("UPSM Elementary", "", "upsm-elem", "UPSM Elementary", True),
  ("UPSM Middle School", "", "upsm-middle", "UPSM Middle", True),
  ("UPSM High School", "", "upsm-high", "UPSM High", False)]),
 (" un-upad", "UPAD", "University Prep Art &amp; Design", [
  ("UPAD Elementary", "", "upad-elem", "UPAD Elementary", True),
  ("UPAD Middle and High School", "Middle and high school share one menu.", "upad-ms-hs", "UPAD Middle and High School", False)]),
]
def link(slug, meal, text):
    return (f'              <a class="un-link" href="{base}{slug}-{meal}.pdf" rel="noopener" target="_blank">'
            f'{text} (PDF)<span class="un-sr"> (opens in a new tab)</span></a>')
out = ['  <section aria-labelledby="un-print-title" class="un-section un-print-menus" id="un-print-menus">',
       '    <h2 id="un-print-title">Printable Menus</h2>', "    <p>Download this month's menus by school.</p>",
       '    <div class="un-grid un-grid-three un-menu-districts">']
for cls, code, name, schools in D:
    out += [f'      <article class="un-card un-district{cls}">', '        <div class="un-district-head">',
            f'          <span>{code}</span>', f'          <h3>{name}</h3>', '        </div>', '        <div class="un-district-body">']
    for head, note, slug, label, sup in schools:
        out += ['          <div class="un-menu-group">', f'            <strong>{head}</strong>']
        if note:
            out.append(f'            <p class="un-note">{note}</p>')
        out.append('            <div class="un-menu-links">')
        out += [link(slug, "breakfast", f"{label} Breakfast"), link(slug, "lunch", f"{label} Lunch")]
        if sup:
            out.append(link(slug, "supper", f"{label} After School Supper"))
        out += ['            </div>', '          </div>']
    out += ['        </div>', '      </article>', '']
out[-1:] = ['    </div>', '  </section>']
print("\n".join(out))
