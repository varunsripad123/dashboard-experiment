# Decision board

A dashboard shows every number and leaves the reader to find what is wrong. A decision board shows only what needs a
person's attention. Each item is a card with what is behind the number, a recommended action, buttons to approve,
escalate or dismiss, the loans underneath, and the full table it came from.

This is a small one on the public SBA loan data, built so that each piece can be rebuilt inside a bank with tools a
bank already has. No model runs when the board is built or opened.

![The board](board.jpg)

Open [out/board.html](out/board.html) in a browser to use it. It is one file with no libraries and no network calls.

## What it does

1. **Rules are files.** [rules.json](rules.json) has seven rules. Each names a measure from the catalog, what to split
   it by, a period, two lines (watch and act), a minimum size so that tiny rows are not flagged, an owner, and what to
   do.
2. **Code checks every rule.** [board.py](board.py) builds each rule's query with the same assembler the picker uses,
   runs it, and compares each row with the rule's lines. That comparison is arithmetic.
3. **The page shows only what crossed a line.** Rows inside their limits are counted, not listed.
4. **Each card says what is behind the number.** For every flagged row, code runs the breakdowns the rule names and
   fills in a sentence: "By lender: the top 3 of 240 hold 49% of the charged-off loans", or "By lender, the biggest
   moves down: ...". Three kinds: how concentrated an amount is, which parts moved it, and where the number is highest
   inside the row. No model writes these, so a line cannot say something its query does not show.
5. **Approve, Escalate, Dismiss.** Each card has the three buttons and a note. A decided card moves to "Already
   decided" and can be undone. The page keeps decisions in the browser and exports them as a file in the same format
   as [decisions.json](decisions.json); `board.py --decisions FILE` reads it back. A decision holds for the level the
   item was at. The item comes back if it gets worse, or when the decision's date passes.
6. **The loans behind it.** Each card opens the largest loans behind its number (10 of them, with the total count):
   dates, lender, industry, amounts. The table used here holds no borrower names.
7. **The overall view.** Each card opens the full table for its rule: every row checked, flagged or not, with this
   card's row marked. That is the old dashboard, one click away.
8. **How this number was made.** The rule in words, each measure and the file it is defined in, the period, and every
   query: the main one, the breakdowns, and the loans.

Three kinds of rule:

| kind | flags a row when | example here |
|---|---|---|
| limit | the number is past a fixed line | charge-off rate by state is 11% or more |
| change | the number moved by more than a set percentage against the same-length period just before | charge-off dollars in a sector rose 30% or more |
| share | the row is more than a set percentage of the total | one lender has 8% or more of all charge-off dollars |

## What the board shows today

949,395 loans, as of 30 September 2026. 7 rules, 655 rows checked, 21 flagged.

| rule | rows checked | flagged | most serious |
|---|---|---|---|
| Charge-off rate by state, loans approved FY2015 to FY2019 | 45 | 3 | FL at 11.5% (act at 11%) |
| Charge-off dollars by industry sector, 12 months against the 12 before | 12 | 3 | Agriculture up 50.6% |
| Each lender's share of charge-off dollars, last 12 months | 492 | 3 | one lender at 8.8% of the total |
| Approved dollars by district office, 12 months against the 12 before | 59 | 8 | New Mexico down 47.1% |
| Average days to first disbursement, by processing method | 3 | 1 | SBA Express at 70 days (watch at 60) |
| Dollar loss rate by lender, loans approved FY2015 to FY2019 | 43 | 3 | one lender at 28.8% |
| Loans charged off, last 3 months against the 3 before | 1 | 0 | up 5.8%, inside the 20% line |

7 items need action, 13 are on watch, 1 is already decided, and 1 rule has nothing flagged. One item (FL) had been
decided at "watch" and came back because it is now at "act".

The limits are made up to show how the board works. Nothing here is an assessment of any state, office or lender.

## Checks

- **Arithmetic on made-up rows.** [test_board.py](test_board.py) puts 120 made-up loans in a scratch database where
  the right answer is known by hand. It checks all three kinds of rule, the minimum size, rows that sit exactly on a
  line, a row that vanished in the current period, the three kinds of "what is behind it" line, the loans list, the
  full table, the decision states, a number that is missing, limits that run downwards, and the period-before dates.
  21 of 21 pass.
- **Planted mistakes.** 18 mistakes were put into `board.py` one at a time (`>=` to `>`, size test dropped, period
  before off by a month, falls listed as rises, loans not limited to the item, and so on). The tests caught 17. The
  one missed was a fall sitting exactly on the act line; a row was added for it and it is now caught.
- **Against direct queries.** The numbers on the board match queries written by hand for the state rates, the sector
  dollars, the lender shares, the district changes and the quarter counts. For the new parts, four figures were
  checked the same way: Florida's top three lenders and their shares, its two highest sectors, one lender's move in
  New Mexico, and New Mexico's loan count.
- **The page.** Opened in a browser: 21 cards, the buttons move a card to "Already decided" and Undo moves it back,
  the loans and full tables open, no errors. An exported decision was read back by `board.py`.
- **The assembler** was already checked against the stage 1 database in [../picker](../picker/README.md).

## Where a model fits

Not at run time. At build time, a person can describe a rule's numbers in a sentence and a model drafts the picks
from the catalog, which the person reviews before the rule is committed. [draft.py](draft.py) tries this: each rule in
`rules.json` has an `ask` sentence, Claude Haiku 5.5 drafted the picks three times per rule, and all 21 drafts were
the same picks as the ones in the file ([drafts.json](drafts.json)). The sentences were written by the same author as
the catalog and name things plainly, so this is the easy case. The watch and act lines, the minimum size, the owner
and the action are typed by a person; the model does not choose them.

## Rebuilding this inside a bank

Nothing has to be carried in except the method. Each piece and what it needs:

| piece | here | inside |
|---|---|---|
| Data | MariaDB in a container | Whatever database holds the numbers. One function, `db()` in `picker/pick.py`, runs a query and returns rows. That is the only place that changes. |
| Measures | `picker/catalog.json`, with 7 measures read from `stage1/measures.json` | The same file in internal Git. Each measure is one SQL expression with a plain meaning. This is the part that has to be pulled out of the legacy code first. |
| Rules | `rules.json` | The same file. A change to a limit is a reviewed change in Git, so there is a record of who moved which line and when. |
| Engine | `board.py`, about 300 lines, Python standard library only | Rewritten or brought in through the normal route for internal code. It uses no third-party packages. |
| Page | one HTML file, no libraries, no network | Served from any internal static host. Or `out/board.json` is shown by something already approved: a shadcn page, Deephaven, or Power BI. The page holds no logic. |
| Decisions | Buttons on the page, kept in the browser, exported to `decisions.json` | The same buttons writing to a table, with the signed-in user's name and time. Escalate would also notify someone; here it only records. |
| Loans behind a card | Ten rows embedded in the page | A link to the records in the system that holds them, subject to who is allowed to see them. |
| Tests | `test_board.py` on made-up rows | The same tests, plus a run of each rule's query next to the legacy number it replaces. |
| Model | none at run time; optional for drafting | Any approved model that can be given written instructions and a list to choose from. If none is approved, rules are written by hand. |
| Schedule | run by hand | Run after each data load. |

The order inside would be: one application, a few measures pulled out and checked against the old numbers, three or
four rules agreed with the people who own them, then the board.

## Limits

- **The limits are invented.** Real ones come from the people who own each number.
- **Seven rules on one table.** A real board would have many more, and too many flagged items stops people reading
  it. Nothing here tests that.
- **Rules are single-number.** No rule combines two measures ("rate is high and volume is rising"), and none looks at
  a trend over more than two periods.
- **A change rule compares two periods only.** Seasonal numbers will be flagged every year unless the rule compares
  with the same period a year before. That option is not built.
- **A missing number is "could not check".** A rate with nothing to divide by is shown as not checked and counted on
  the page. It is never treated as within limits.
- **"What is behind it" states facts, not causes.** "Three lenders hold 49%" does not say whether that is unusual;
  a lender with half the lending would be expected to have half the charge-offs. Comparing each share with a
  baseline is not built.
- **Averages can be pulled by a few rows.** The slow-disbursement card shows one loan at 4,043 days. The loans list
  makes that visible; the rule itself does not guard against it.
- **Decisions stay in the browser until exported.** There is no sign-in, the name is typed, and Escalate does not
  notify anyone. Saving in the browser was not checked here because the preview used for testing blocks it; the page
  then keeps decisions only until it is closed.
- **Building takes about 30 seconds** on this data, because each flagged row runs its own breakdown queries.
- **No access control.** Everyone who can open the page sees every item.
- **The page was looked at in one browser**, light theme, desktop width.
- **Public data.** The work of defining measures from legacy code is not part of this.

## Run it

Needs the test database with `sba_wide` loaded (`picker/db/load.sh`).

    python3 board/board.py          # writes out/board.json and out/board.html
    python3 board/test_board.py     # the checks on made-up rows
    python3 board/draft.py          # optional, needs the Claude command-line tool signed in
