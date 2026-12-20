# Picking from a list instead of writing the query

A plain-English reporting request goes to a model. The model does not write SQL. It picks a dataset, measures, fields,
filter values and a period from a fixed catalog, and code builds the query from the picks. This is the approach in
Ramp's post "Saving Time and Money with Decision Models" (17 December 2026), tried here on public loan data with a
foundation model, to answer two questions: does the same request get the same picks every time, and how often are the
picks right.

## Result

222 requests, each asked 5 times of Claude Haiku 5.5, three ways (1,110 answers each).

| | batches of about 56 | one call per request | one call, two notes added to the catalog |
|---|---|---|---|
| right | 1,077 (97.0%) | 1,042 (93.9%) | 1,062 (95.7%) |
| right number, extra columns | 0 | 21 (1.9%) | 18 (1.6%) |
| declined | 23 | 17 | 12 |
| refused by the check | 0 | 11 | 8 |
| skipped | 2 | 0 | 0 |
| **wrong** | **8 (0.7%)** | **19 (1.7%)** | **10 (0.9%)** |
| requests right in all 5 runs | 202 of 222 | 186 | 191 |
| requests with the same result in all 5 runs | 199 of 222 (89.6%) | 184 (82.9%) | 186 (83.8%) |
| time per request | not measured | median 2.0 s, 90% under 3.2 s | median 2.1 s, 90% under 3.1 s |

- **Right**: the query built from the picks returns the same rows as a right answer, or the model correctly said
  "cannot answer" or "unclear".
- **Right number, extra columns**: every number asked for is there, plus a measure nobody asked for (usually dollars
  next to a count).
- **Declined**: the model said "cannot answer" or "unclear" when an answer existed, or gave the other of the two. No
  number is shown.
- **Refused by the check**: the pick was not complete or not in the catalog, so no query ran. All 19 were "ok" with no
  measure, and 18 of them also had no period.
- **Skipped**: the model left the request out of its answer file (batches only).
- **Wrong**: a query ran and its rows are not a right answer. This is the outcome that matters.

No pick named anything outside the catalog in any of the 3,328 answers.

## What the three runs show

**One call per request did worse than batches.** 1.7% wrong against 0.7%, and fewer requests came out the same every
time. The reason is not known. One request shows the difference: "How many 7(a) loans were approved in fiscal year
2019?" was called "unclear" in 5 of 5 batch runs, and in single calls it was filtered to the processing method
"7a General" in 4 of 5, which is a wrong number.

**Two lines added to the catalog fixed two requests.** The notes are in `pack/NOTES-v2.md`: every loan here is a 7(a)
loan, and franchise brand is blank for non-franchises. Both requests they were written for went from wrong in 4 of 5
runs to right in 5 of 5. Wrong answers fell from 19 to 10.

**After the notes, every wrong answer was on a request that should not have been answered.** Of the 830 answers to
requests the catalog can answer, 0 were wrong. The 10 wrong answers were guesses on 5 requests that are vague or
outside the format:

| request | runs wrong | should have been |
|---|---|---|
| total loans YTD vs same period last year | 4 of 5 | cannot answer: the format cannot compare two periods |
| Give me the performance of the 2015 book | 3 of 5 | unclear: no measure is named |
| What's the rate in Texas? | 1 of 5 | unclear: interest rate or charge-off rate |
| charge-offs for 2020 | 1 of 5 | unclear: count or dollars |
| Is the book getting riskier? | 1 of 5 | unclear |

**Asking three times and answering only when all three agree helps with single calls, not with batches.** Share of
queries run that were wrong:

| | asked once | three must agree |
|---|---|---|
| batches | 1.0% | 0.7% |
| one call per request | 2.3% | 0.3% |
| one call, notes added | 1.2% | 0.07% |

Agreement costs three calls and answers fewer requests (about 66% get a query instead of 75%; the rest are sent back
to the person). In the batch runs the same mistake repeated, so agreement did not catch it.

**Speed and cost.** One call makes the whole pick: median 2.0 seconds, 90% under 3.2 seconds, slowest 7.2 seconds.
The tool reported about $0.48 per 1,000 requests, with about 12,400 tokens in and 410 out per call. Ramp's table
times one small decision per call, so the numbers are not like for like.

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
  a calendar year"), `CATALOG.md` (generated from the catalog) and `NOTES-v2.md` (the two added lines).
- `questions.txt` has the 222 requests and the answers that count as right. 33 requests have more than one right
  answer.
  - Set A (158): written by the catalog's author, in business wording.
  - Set B (64): written by a separate model that was told only what the data is about. Used as it came.
  - 38 need something the catalog does not have. 18 are vague enough that a person should be asked.
- `call.py` makes one model call per request, with a JSON schema whose lists are the catalog's, and records the time
  and cost of each call.
- `score.py` scores the answers by running the queries on the real data and comparing rows.
- `runs/` has the model's answers: `haiku` (batches), `haiku-single`, `haiku-single-v2`. `results/` has, for each,
  every request that was not right in all five runs.

## How it was run

- **Batches**: each run was 4 batches of 55 or 56 requests, in a different shuffled order each run, each batch given
  to a fresh Claude Haiku 5.5 agent with the two pack files. The agent wrote JSON freely and code checked it after.
- **One call per request**: the Claude command-line tool in print mode, no tools, the same instructions and catalog as
  the system prompt, the request as the only message, and the answer forced into the pick format by a JSON schema.
  Eight calls at a time.

In both, the model could not see the right answers.

## Limits

- **One model.** Only Claude Haiku 5.5 was tried.
- **Default sampling.** The temperature could not be set. The repeat numbers are for default settings.
- **The schema is loose.** It forces names and values to be from the catalog, but not that an "ok" answer has a
  measure and a period. That is where the 19 refusals came from.
- **No confidence scores.** Ramp's decision model returns a score per option and asks the user when two are close. A
  foundation model called this way gives no scores, so "unclear" is the model's own judgement. Agreement between
  three calls is the stand-in tried here.
- **Same author.** The catalog, the rules and set A were written by the same author, a Claude model. Set B is the
  fairer test.
- **The notes were written after seeing the misses.** They show that a miss can be fixed with a line in the catalog.
  They do not show how a catalog does on requests nobody has seen yet.
- **Right answers are judgement calls for vague requests.** Where two readings are reasonable, both are listed. A
  different person would draw some of those lines differently. Nothing was relabelled after the runs. "Right number,
  extra columns" was added as its own outcome after the single-call runs showed it; before that those counted as
  wrong.
- **Small catalog.** 27 measures and 24 fields on one table. A bank has hundreds of measures across many tables, with
  more names that sound alike.
- **What the format cannot say.** No comparison of two periods, no medians, no "at least N" conditions, no
  loan-by-loan lists, no ratios that are not already a measure. 22 of the 64 set B requests needed one of these or
  data that is not there.

## Run it

Needs the test database container and the SBA files (`rill-trial/download_data.sh`). `call.py` needs the Claude
command-line tool, signed in.

    bash picker/db/load.sh
    python3 picker/pick.py catalog
    python3 picker/score.py expected
    python3 picker/score.py score haiku
    python3 picker/call.py haiku-single 5
    python3 picker/score.py score haiku-single
    python3 picker/call.py haiku-single-v2 5 --notes picker/pack/NOTES-v2.md
    python3 picker/score.py score haiku-single-v2
