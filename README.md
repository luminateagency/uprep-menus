# U Prep School Menus

Drop Variety's PDFs here once a month. The calendars and PDF links on the nutrition page update on their own.

## Each month

1. Go to **github.com/luminateagency/uprep-menus/upload/main/inbox**
2. Drag in all the PDFs from Variety. Send them all at once.
3. Click **Commit changes**.
4. Wait about 2 minutes. You get a GitHub email titled **"Menus updated"**.
5. Finalsite picks up the new calendars within about an hour. Nothing else to do.

Do not rename the files. Extra copies like "(2)" are fine. The newest one is used.
UPAGrn, UPAPrpl and UPAYel files are skipped on purpose. They match UPA High.

## Read the email

- **Menus updated** shows a table. Each school should have school days and no school days. A school with 0 school days means something is wrong. Tell Luminate.
- **Warnings** are not errors. They say things like "two files for one school" or "a swap was not found."
- **Menu build FAILED** means nothing changed. The old menus stay live. The email says which school failed. Read that line, then follow "If a run fails."

## Swap a meal

1. Open **swaps.csv** in the repo and click the pencil.
2. Add one line. Example:

   `2026-12-03,upsm-elem,lunch,Pull Apart Pepperoni Pizza,Cheese Pizza,Vendor change`

3. Columns: date, school, meal, old item, new item, note.
4. Meal is `breakfast`, `lunch` or `supper`. Type the old item exactly as it shows on the menu.
5. Click **Commit changes**. Finalsite updates within about an hour.
6. Also update the **Menu Changes** box on the page by hand. That box is not automatic.

School codes: `upa-et`, `upa-mm`, `upa-middle`, `upa-high`, `upsm-elem`, `upsm-middle`, `upsm-high`, `upad-elem`, `upad-ms-hs`. Use `all` to swap at every school.

To undo a swap, delete its line.

## If a run fails

1. Open the **Actions** tab. Click the red run.
2. Read the line under "Checks failed."
3. Common causes:
   - **A school has zero menu days.** A PDF is missing or is the wrong month. Add the missing PDF and commit again. The old PDFs are still in the inbox.
   - **Could not find a month and year.** Variety changed the PDF layout. Tell Luminate.
   - **No school match.** A new file name. Tell Luminate.
4. Nothing goes live until every school passes.

## What is where

| Folder | What it holds |
|---|---|
| `inbox/` | Where you drop PDFs. It empties after each run. |
| `archive/` | Old PDFs, by month. |
| `data/` | The parsed menu data, by month. |
| `public/feeds/` | The 9 calendar feeds Finalsite reads. |
| `public/pdf/` | The printable PDFs, with names that never change. |
| `scripts/` | The code. |
| `docs/` | The Printable Menus section for the Finalsite page. |

Feed links look like `https://luminateagency.github.io/uprep-menus/feeds/upa-et-menu.ics`.
PDF links look like `https://luminateagency.github.io/uprep-menus/pdf/upa-et-lunch.pdf`.
