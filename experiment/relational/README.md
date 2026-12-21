# Numbers that live on different tables

The picker and the decision board were built on one flat table. Real dashboards sit on many related tables, and that
is where totals go wrong without anyone noticing. This folder moves the same approach (a pick names things from a
list, code builds the query) onto a relational database and checks where it holds.

**Database:** Apache Fineract's lending tables, with a made-up loan book of 10,150 loans, 135,192 instalments and
94,786 money movements across 17 offices. Nine tables are used.

## The problem, shown

One question: active loans, principal outstanding, principal overdue and repayments taken in during 2026, by region.
The natural way to write it is one query that joins every table. Next to the right answer (`python3 naive.py`):

| North Region | one big join | right | times too big |
|---|---|---|---|
| Active loans | 17,422 | 2,499 | 7.0x |
| Principal outstanding | 22,599,272 | 3,937,822 | 5.7x |
| Principal overdue | 1,783,468 | 441,592 | 4.0x |
| Repayments taken in | 4,304,150 | 4,304,150 | 1.0x |

The query runs without an error. Each loan row is repeated once per repayment, so everything that sits on the loan is
counted several times, while the repayments themselves come out right. It also silently drops the 280 active loans
that have no client (loans made to a group itself).

## The rule that prevents it

1. **Every measure belongs to one table** and is added up there first.
2. **Tables are only joined from the "many" side to the "one" side**: an instalment to its loan, a loan to its
   client, a client to its branch. Going that way never repeats a row.
3. **Results are put side by side only after adding up**, matched on the group (the branch, the month).
4. **Anything that cannot be done this way is refused**, with the reason.

[model.json](model.json) holds what this needs, written by hand: 9 tables with their keys, 13 links, 20 measures each
on one table, 5 formulas over those measures, and 12 fields. [rel.py](rel.py) builds the query.

Where two routes exist between tables, each field names the one it means. A loan reaches an office through its
client or through its officer, and 1,352 loans give a different answer. So there are two fields, `client_branch` and
`officer_branch`, and nothing picks a route by guessing.

## What was checked

`python3 test_rel.py` runs 33 checks; all pass.

| Check | What it shows | Result |
|---|---|---|
| The model's claims | Every key is unique and every link points at a row that exists (`rel.py verify`) | 22 of 22 hold |
| Hand-written queries | 22 picks compared with queries written by hand, one per measure, each straight at its own table and merged outside the builder | 22 of 22 match |
| Never changes | A measure gives the same numbers alone as next to any other measures, for every measure and every field it can be split by. A join that repeats rows cannot pass | 1,263 results equal |
| Adds up | Grouped sums and counts add up to the ungrouped figure | 156 equal |
| Refusals | Picks that cannot be answered correctly are refused with the reason | 8 of 8 |

The cases cover the things that usually break:

- **Rows with nothing on the other side.** A branch with no clients shows 0, not a missing row. Officers with no
  loans are listed. Loans with no client show under `(none)` and are not dropped.
- **Two routes.** Loans by the officer's branch differ from loans by the client's branch.
- **Different levels.** Collection rate divides repayments (one row per payment) by what fell due (one row per
  instalment), by branch.
- **Rows that should not count.** 1,702 reversed entries stay in the table and are left out of repayments. A loan
  paid off today still has an arrears row and is not counted as in arrears.
- **A table that points at itself.** A branch's region is its parent office.
- **Today.** A period never runs past the as-of date, even though repayment schedules do.
- **Five tables in one row**: clients, loans, arrears, instalments, transactions.

Refused, with the reason given:

| Asked for | Why it is refused |
|---|---|
| What fell due, by the branch that took the payment | Only payments have that branch; an instalment does not |
| Clients by loan officer | No agreed route from the client table to an officer |
| Anything by group membership | A client can be in two groups, so it would be counted twice |
| Active loans "in the last 3 months" | It is a figure as of today and has no date |

**Planted mistakes.** 23 mistakes were put into the builder and the model one at a time: a join that drops unmatched
rows, groups with no key not matched, reversed entries counted, the officer's branch taken through the client, a link
on the wrong column, and so on. The tests caught 22. The one missed (grouping by name alone, so two offices with the
same name would merge) needs two offices with the same name, which this data does not have.

## The decision board on top

[board_rel.py](board_rel.py) runs the same board engine and page as [../board](../board/README.md) with this builder
in place of the single-table one. The board's arithmetic is unchanged. Seven rules in [rules.json](rules.json), each
crossing tables:

| Rule | Tables | Flagged |
|---|---|---|
| Principal overdue as a share of outstanding, by client branch | arrears, loan, client, office | 4 of 13 |
| Collection rate by client branch, last 3 months (flags low) | transaction, instalment, loan, client, office | 2 of 13 |
| Share of an officer's active loans in arrears | arrears, loan, staff | 5 of 37 |
| Applications waiting, by officer | loan, staff | 3 of 43 |
| Principal paid out by region, 3 months against the 3 before | loan, client, office, office | 3 of 3 |
| Repayments taken in at each branch, 3 months against the 3 before | transaction, office | 0 of 12 |
| Each branch's share of reversed entries, last 12 months | transaction, office | 2 of 12 |

6 cards need action, 13 are on watch, 1 rule has nothing flagged. The "what is behind it" lines work across tables
too: each is the rule's own pick narrowed to the row and split another way, and goes through the same check. Two were
compared with hand-written queries (the three officers holding 87% of one branch's overdue principal, and the three
branches behind a region's fall).

Two changes were made to the board engine for this, both tested in `board/test_board.py`:

- **A missing number is "could not check", never "within limits".** Before, a rate with nothing to divide by passed
  as fine. Now it is shown as not checked and counted on the page.
- **A limit can be "or less"**, for numbers where low is bad.

The limits are made up. Nothing here is an assessment of anything.

## Where it breaks or stops

- **Many-to-many is refused, not solved.** "Loans by the groups a client belongs to" cannot be asked. Doing it right
  needs a rule for splitting a loan across groups, which is a business decision.
- **One level of hierarchy.** Region is the parent office. "This office and everything under it" at any depth is not
  built.
- **The model is written by hand.** `verify` proves keys are unique and links point somewhere. It cannot tell that a
  link is on the wrong column if the wrong column happens to hold valid ids; the hand-written cases caught that, not
  `verify`. And it cannot tell which of two routes a business means. A person has to say.
- **A row of zeros can appear.** When one table has rows with no branch and another has none, `(none)` shows with 0.
- **Mixed timing is allowed.** A figure as of today can sit next to a figure for a period. The card says which is
  which, but it is easy to misread.
- **Two things with the same name** stay separate in the builder, but that is not tested.
- **The loans behind a card** are not built for related tables.
- **One currency.** Fineract supports several; adding amounts across currencies would be wrong and nothing here
  stops it.
- **Size.** A five-table query by branch takes about 0.3 seconds here. Nothing was tried at millions of rows.
- **Made-up data**, generated evenly, so the flagged rows are not interesting in themselves.
- **No model was used.** Drafting picks from plain English against this model was not run.

## What this means for a real system

The query builder is small (about 390 lines). The work is the model: someone has to write down, per system, which
table each number lives on, how the tables link, and which route each field means. `verify` and the "never changes"
check can then be run against the real database with no hand-written queries at all, which makes them the first
checks worth running inside.

## Run it

Needs the test database container (`setup/start_db.sh`).

    relational/db/load.sh                   # builds the fin_rel database, about a minute
    python3 relational/rel.py verify        # the model against the database
    python3 relational/test_rel.py          # all 33 checks, about a minute
    python3 relational/naive.py             # the one-big-join comparison
    python3 relational/board_rel.py         # writes out/board.html

Table definitions come from Apache Fineract (Apache License 2.0), through `measures-audit/db/schema.sql`.
