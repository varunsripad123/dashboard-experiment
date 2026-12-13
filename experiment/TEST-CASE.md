# Test case: Fineract "Aging Summary" report

The question being tested: can an English description of a real banking report produce the same result every time code is generated from it?

Everything here is public code and synthetic data. Nothing from the bank.

## The original

- **System:** Apache Fineract, an open-source core banking platform (Apache License 2.0).
- **Report:** "Aging Summary (Arrears in Months)", one of Fineract's stock reports.
- **Where it lives:** Fineract stores each report as SQL text in its `stretchy_report` table. The query is in [original/aging_summary.sql](original/aging_summary.sql), unmodified.
- **What it shows:** active loans grouped into seven arrears buckets, per currency, with the number of loans and principal and interest figures for each bucket.

A second report, "Portfolio at Risk", is saved in [original/portfolio_at_risk.sql](original/portfolio_at_risk.sql) as a follow-up case.

## Tables the report reads

Only these five tables and columns are needed. The rest of Fineract does not have to run.

| Table | Columns used |
|---|---|
| `m_office` | `id`, `hierarchy` |
| `m_client` | `id`, `office_id` |
| `m_loan` | `id`, `client_id`, `currency_code`, `loan_status_id`, `principal_disbursed_derived`, `interest_charged_derived`, `principal_repaid_derived`, `interest_repaid_derived` |
| `m_loan_arrears_aging` | `loan_id`, `principal_overdue_derived`, `interest_overdue_derived`, `overdue_since_date_derived` |
| `m_organisation_currency` | `code`, `name` |

Parameters: `officeId`, `currencyId` (-1 means all), `currentUserHierarchy`.

## Traps in the original

These are the places where a loose English description is likely to produce different code on different runs. Each one is read directly from the SQL.

1. **"Active" is a code.** Only loans with `loan_status_id = 300` count.
2. **Loans with no arrears record are "On Schedule".** A missing row is treated as overdue since today.
3. **Bucket edges.** The labels read "0 - 30", "30 - 60", but the code uses under 1, under 31, under 61, under 91, under 181, under 361 days. Day 30 falls in "0 - 30" and day 31 in "30 - 60".
4. **The title says months, the buckets are days.** The column header is "Days In Arrears".
5. **Empty buckets still appear.** All seven rows are shown for each currency, with zeros.
6. **Bucket order is fixed.** Rows are sorted by a hidden position number, not alphabetically.
7. **Access is by office hierarchy.** A user sees loans only for offices under their own place in the hierarchy, matched by a text prefix.
8. **The result depends on today's date.** It uses the current date, so the same data gives different buckets on different days. The test must fix the date.
9. **"Original Principal" means principal disbursed**, not principal outstanding.

In the Portfolio at Risk report, the fourth calculation option divides by penalties overdue where the other three options divide by the outstanding amount. That looks like a slip in the original. It raises a real question for "rebuild exactly": reproduce it or fix it?

## Protocol

1. Create the five tables in MySQL or MariaDB and load synthetic loans that hit every trap above (boundary days 0, 1, 30, 31, 60, 61; a loan with no arrears row; a closed loan; two currencies; two office branches).
2. Run the original SQL with a fixed date. Save the output as the expected result.
3. Write the English description of the report.
4. Generate code from the description three times, each in a fresh session with no memory of the others.
5. Run each generated version on the same data. Record, for each run: does it match the expected result, and if not, which trap it missed.
6. Tighten the description where runs disagreed. Repeat steps 4 and 5.
7. Report: runs matched out of three at each round, which traps caused misses, and what the description had to say before all three matched.

## How to run it

```bash
./setup/start_db.sh
```

```bash
./setup/run_sql.sh original/aging_summary.sql 1 -1 .
```

The first starts MariaDB 11 in Docker and loads 21 synthetic loans. The second runs a query with the date fixed at 2026-12-01. Its arguments are the SQL file, office id, currency (-1 for all) and the user's hierarchy.

## Results

**Steps 1 and 2 are done (12 Dec 2026).** The original report runs unmodified against the synthetic data, and a rerun gives identical output.

Expected results are saved for four cases:

| File | Office | Currency | User |
|---|---|---|---|
| [expected/head_office_all.tsv](expected/head_office_all.tsv) | Head Office | all | head office |
| [expected/branch_north_all.tsv](expected/branch_north_all.tsv) | Branch North | all | head office |
| [expected/head_office_usd.tsv](expected/head_office_usd.tsv) | Head Office | USD | head office |
| [expected/head_office_seen_by_north_user.tsv](expected/head_office_seen_by_north_user.tsv) | Head Office | all | Branch North user |

Running it confirmed the nine traps and exposed three more:

10. **"On Schedule" loans can carry overdue amounts.** A loan whose arrears record has no date, or a date in the future, lands in "On Schedule" with its overdue principal still counted. Head Office shows 4 such US Dollar loans with 1,100 overdue.
11. **A loan in an unconfigured currency vanishes.** The synthetic GBP loan appears in no row, because GBP is not in the organisation's currency list.
12. **Rows are sorted by currency code but show the currency name.** "Euro" comes before "US Dollar" because EUR sorts before USD.

**Steps 3 to 7 are not started:** no English description written, no code generated, no consistency measured.

### Round 1: description-v1.md (12 Dec 2026)

Three separate generations from [description-v1.md](description-v1.md). Each saw only the description, the table definitions and the parameter names. None saw the original query or each other. Queries are in `generated/v1/`. Check any of them with `python3 setup/compare.py generated/v1/run-1.sql`.

| | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| Matches the original (4 cases) | 0 of 4 | 0 of 4 | 0 of 4 |
| Shows empty buckets as zero rows | yes | yes | **no** |
| Loan in unconfigured currency (GBP) | shown (original hides it) | shown | shown |
| Loan that became overdue today (0 days) | "0 - 30" (original: "On Schedule") | "0 - 30" | "0 - 30" |
| Loan with a future overdue date | "On Schedule" (same as original) | "On Schedule" | **"0 - 30"** |
| Bucket edges at 30/31, 60/61, 90/91 ... | correct | correct | correct |
| Active only, office hierarchy, currency filter | correct | correct | correct |
| Column header | "Currency" (original: "currency") | "Currency" | "Currency" |

- **Match to the original: 0 of 3.**
- **Consistency: runs 1 and 2 gave identical output on all four cases; run 3 differed from both.** So 2 of 3 agreed with each other, and all three were wrong.
- The three queries are written very differently (nested subqueries, WITH clauses, a single GROUP BY) even where their output agrees.
- Not tested: more than three runs, other AI models, or a tightened description.

### Round 2: description-v2.md (12 Dec 2026)

[description-v2.md](description-v2.md) is v1 plus 16 lines covering the gaps round 1 exposed: where the currency list comes from, zero days and blank or future dates, explicit day ranges, empty buckets, exact column headers and currency order. Three fresh, separate generations; queries are in `generated/v2/`.

| | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| Matches the original (4 cases) | 4 of 4, exact | 4 of 4, exact | 4 of 4, exact |

- **Match to the original: 3 of 3**, identical text output including headers and number format.
- The three queries are still written differently from each other (three different files); only their output is the same.

### Summary

| Description | Length | Runs matching the original |
|---|---|---|
| v1, plain English | 15 lines | 0 of 3 |
| v2, v1 plus edge-case rules | 31 lines | 3 of 3 |

Limits to state plainly:

- The lines added in v2 were written after reading the original query and seeing which rows differed. The description was fitted to this test data. It has not been checked against a second, unseen set of loans.
- Three runs per round, one AI model, one report.
- The generated code differs every time. Sameness was established by running it and comparing output with the original, not by reading the English.

### Unseen-data check (12 Dec 2026)

To test whether description v2 was only fitted to the first 21 loans, the same generated queries were run on a second data set built afterwards: 300 random loans (205 active), 7 offices in three levels, 5 currencies (two not configured, one configured with no loans), blank amounts, blank and future dates. No description or query was changed. Built by `setup/make_data2.py`; check with `python3 setup/compare2.py generated/v2/run-1.sql`.

Each query was compared with the original on 12 combinations of office, currency and user.

| | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| v1 queries | 1 of 12 | 1 of 12 | 1 of 12 |
| v2 queries | 12 of 12 | 12 of 12 | 12 of 12 |

The one case the v1 queries pass is a currency with no loans, where every version returns nothing.

Still not tested: other AI models, more than three runs, a second report, real production-size data.

### Round 3: description-v3.md, fixed format (12 Dec 2026)

[description-v3.md](description-v3.md) holds the same rules as v2, reorganised under four fixed headings (Data, Rules, Layout, Access) with the buckets as a numbered list. No information was added. Three fresh, separate generations; queries are in `generated/v3/`.

| | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| First data set (4 cases) | 4 of 4, exact | 4 of 4, exact | 4 of 4, exact |
| Second data set (12 cases) | 12 of 12 | 12 of 12 | 12 of 12 |

- The fixed format did as well as v2's free text. With both at 3 of 3, this test cannot show that one is better than the other.
- The three queries are again three different files.

### All rounds

| Description | Form | Runs matching the original |
|---|---|---|
| v1 | 15 lines, plain English | 0 of 3 |
| v2 | 31 lines, plain English plus edge-case rules | 3 of 3 |
| v3 | 30 lines, same rules under fixed headings | 3 of 3 |
