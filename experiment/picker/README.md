# Picking from a list instead of writing the query

A plain-English reporting request goes to a model. The model does not write SQL. It picks a dataset, measures, fields,
filter values and a period from a fixed catalog, and code builds the query from the picks. This is the approach in
Ramp's post "Saving Time and Money with Decision Models" (17 December 2026), tried here on public loan data with a
foundation model, to answer two questions: does the same request get the same picks every time, and how often are the
picks right.

## Result

222 requests, each asked 5 times of Claude Haiku 5.5 (1,110 answers).

| | answers | right | declined | skipped | wrong |
|---|---|---|---|---|---|
| all | 1,110 | 1,077 (97.0%) | 23 | 2 | 8 (0.7%) |
| written by the catalog's author (158 requests) | 790 | 775 (98.1%) | 8 | 1 | 6 |
| written by a model that never saw the catalog (64 requests) | 320 | 302 (94.4%) | 15 | 1 | 2 |
| requests the catalog can answer (166) | 830 | 803 (96.7%) | 19 | 2 | 6 |
| requests the catalog cannot answer (38) | 190 | 189 (99.5%) | 0 | 0 | 1 |
| requests a person should be asked about (18) | 90 | 85 (94.4%) | 4 | 0 | 1 |

- **Right**: the query built from the picks returns the same rows as a right answer, or the model correctly said
  "cannot answer" or "unclear".
- **Declined**: the model said "cannot answer" or "unclear" when an answer existed, or gave the other of the two. No
  number is shown, so nothing wrong reaches the reader.
- **Skipped**: the model left the request out of its answer file.
- **Wrong**: a query ran and its rows are not a right answer. This is the outcome that matters.

No pick was outside the catalog: the check refused 0 of 1,108 answers.

**Same every time?** 199 of 222 requests (89.6%) gave the same rows, or the same non-answer, in all five runs. 202 of
222 were right in all five.

**Does asking several times and requiring agreement help?** Not much. Of the queries that ran, 1.0% were wrong when
asked once and 0.7% when three runs had to agree. The mistakes that matter are repeated, not random: one request was
wrong the same way in all five runs.

## The 8 wrong answers (4 requests)

| request | runs wrong | what happened |
|---|---|---|
| Largest franchise brands by loan count, top 15, all time | 5 of 5 | Grouped by franchise brand without keeping only franchises. The top row is the blank brand (853,408 non-franchise loans), so the list has 14 brands. The instructions say "do not add filters the request did not ask for", and the model followed that. |
| charge-offs for 2020 | 1 of 5 | Count or dollars is not said. Four runs said "unclear"; one picked the count. |
| total loans YTD vs same period last year | 1 of 5 | The format cannot compare two periods. Four runs said "cannot answer"; one returned all of 2025 next to nine months of 2026. |
| loans with term over 20 yrs approved last yr, how many and avg amount | 1 of 5 | "last yr" was read as the 12 months to today instead of calendar 2025. |

## Two declines worth knowing about

- "How many 7(a) loans were approved in fiscal year 2019?" was called "unclear" in 5 of 5 runs. Every loan in the data
  is a 7(a) loan, but the catalog never says so, and one processing method is named "7a General". The model could not
  tell which was meant. That is a gap in the catalog, found by the model declining.
- "How many Community Advantage loans were approved in total?" was "unclear" in 2 of 5 runs: the data has four
  processing methods with that name in them.

## What was built

- `db/load.sh` loads the public SBA 7(a) loan files (949,395 loans, FY2010 to 30 Sep 2026) into a local database with
  32 columns. Totals match the stage 1 database.
- `pick.py` holds the catalog, the check and the assembler.
  - Catalog: 4 datasets (the same loans counted by approval, first disbursement, payoff or charge-off date), 27
    measures, 24 fields, 364 stored values. The 7 approval measures from `stage1/measures.json` are read from that
    file, not copied.
  - Check: every name and value in a pick must be in the catalog, or the pick is refused.
  - Assembler: turns a checked pick into one `SELECT`. Nothing the model writes reaches the query except names and
    values that are in the catalog.
- `pack/` is what the model reads: `INSTRUCTIONS.md` (the answer format and eight rules, such as "a year on its own is
  a calendar year") and `CATALOG.md` (generated from the catalog).
- `questions.txt` has the 222 requests and the answers that count as right. 33 requests have more than one right
  answer.
  - Set A (158): written by the catalog's author, in business wording.
  - Set B (64): written by a separate model that was told only what the data is about. Used as it came.
  - 38 need something the catalog does not have. 18 are vague enough that a person should be asked.
- `score.py` hands out the requests and scores the answers by running the queries on the real data and comparing rows.
- `runs/haiku/` has the model's answers. `results/haiku.json` has every request that was not right in all five runs.

## How it was run

Each run was 4 batches of 55 or 56 requests, in a different shuffled order each run, each batch given to a fresh
Claude Haiku 5.5 with the two pack files. 20 batches in all. The model could not see the right answers and was told
not to run anything.

## Limits

- **Batches, not single calls.** Each model call answered about 56 requests in one go. A real system makes one call
  per request, or one per decision as Ramp does. Neighbouring requests may have helped or hurt.
- **No speed or cost numbers.** Nothing here measures latency, which is the main claim in Ramp's post.
- **No forced choice.** The model wrote JSON freely and code checked it afterwards. A real system would force the
  choice with a schema. It did not matter here (0 refused), but 2 requests were skipped.
- **No confidence scores.** Ramp's decision model returns a score per option and asks the user when two are close. A
  foundation model called this way gives no scores, so "unclear" is the model's own judgement.
- **Default sampling.** The temperature could not be set. The repeat numbers are for default settings.
- **One model.** Only Claude Haiku 5.5 was tried.
- **Same author.** The catalog, the rules and set A were written by the same author, a Claude model. Set B is the
  fairer test, and it scored lower (94.4% against 98.1%).
- **Right answers are judgement calls for vague requests.** Where two readings are reasonable, both are listed. A
  different person would draw some of those lines differently. Nothing was relabelled after the runs.
- **Small catalog.** 27 measures and 24 fields on one table. A bank has hundreds of measures across many tables, with
  more names that sound alike.
- **What the format cannot say.** No comparison of two periods, no medians, no "at least N" conditions, no
  loan-by-loan lists, no ratios that are not already a measure. 22 of the 64 set B requests needed one of these or
  data that is not there.

## Run it

Needs the test database container and the SBA files (`rill-trial/download_data.sh`).

    bash picker/db/load.sh
    python3 picker/pick.py catalog
    python3 picker/score.py expected
    python3 picker/score.py score haiku
