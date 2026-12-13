# Phase 1: Discovery — "Kill the dashboards"

Working notes. Status: first draft, 12 Dec 2026. Sections A–C are my research; Section D is yours to fill in.

**The question this phase answers:** why do so many separate dashboards exist, and what would a single platform have to do before teams stop building their own?

---

## A. What counts as a "dashboard"

The manager's definition is broad: any way data is shown to a person. Sorting them by what they do (not what they're built in) gives five types.

| # | Type | What it does | Example from the call | What it needs from a platform |
|---|------|--------------|-----------------------|-------------------------------|
| 1 | **Extract** | Runs a query, hands back a file | "Download a CSV" reports | Saved query, schedule, export |
| 2 | **Status list** | Shows a person their own records | "My requests" portal pages | Filter by who is logged in, sort, search |
| 3 | **Analytics view** | Totals, pivots, charts, filters | Tableau / Power BI style | Metrics, dimensions, chart types |
| 4 | **Workflow view** | Data plus actions (approve, resolve, reassign) | Ops screens in custom apps | Everything in 3, plus buttons that call other systems |
| 5 | **Live monitor** | Data that updates by the second or minute | Intraday ops or trading screens | Streaming data, not periodic queries |

**Working guess:** types 1–3 are most of the count and are the easiest to replace. Types 4 and 5 are fewer but are where most custom code lives. Your inventory (Section D) will test this.

---

## B. Why teams build custom instead of using Power BI or Tableau

Each reason points to something the platform must provide once, centrally. If it doesn't, teams will keep building their own.

| Reason teams go custom | What the platform must do instead |
|------------------------|-----------------------------------|
| **Entitlements.** Who can see which clients or accounts follows the bank's own access rules. | Apply access rules in the data layer, so every dashboard inherits them automatically. |
| **Actions.** Users need to do something with the data, not only look at it. | Let a spec declare actions that call approved services. |
| **Freshness.** BI extracts are hours old; ops needs intraday or live. | Query live where possible; offer a streaming option for type 5. |
| **Custom calculations.** Business or regulatory logic that is awkward in BI formula languages. | Define each metric once in a shared semantic layer. |
| **Controls and audit.** Production reports go through change management. | Version every spec, require approval, log who ran what. |
| **Licensing cost.** Per-user BI licences add up across thousands of staff. | One shared runtime; licence BI tools only where they add value. |
| **History.** Built before BI tools existed, never migrated. | A migration path: run old and new side by side, then retire. |
| **Team habits.** Each team builds in the stack it knows. | Make the platform easier than writing code. |

---

## C. What already exists

### Semantic layers (define metrics once, reuse everywhere)

- **Snowflake semantic views.** Native to Snowflake, which the bank already uses. Metrics and dimensions are defined as database objects. Snowflake's AI tooling (Cortex Analyst) answers plain-English questions against them, and "Semantic View Autopilot" can generate them, including from existing Power BI models (generally available Aug 2026, with gaps around report-level measures and time-intelligence functions). **Most relevant option** because it sits where the data and the access policies already are.
- **dbt Semantic Layer, Cube, Looker (LookML).** Same idea from other vendors. Useful if the bank already runs one of them.
- **Apache Ossie** (formerly Open Semantic Interchange). An open standard for exchanging semantic definitions between tools, backed by Snowflake, Salesforce, dbt Labs, Google, Databricks and others. Still early: latest released spec is 0.1.1 and the project is in Apache incubation. Worth naming as a way to avoid lock-in; not something to depend on yet.

### "BI as code" tools (a dashboard is a text file, not a hand-built app)

- **Evidence.** A report is one file combining SQL, text and charts, reviewed like code.
- **Lightdash.** Builds on metrics already defined in dbt.
- **Rill.** Dashboards defined in SQL and YAML; built for speed on time-based metrics; weaker on governed enterprise reporting.

These prove the core idea works: a dashboard can be a small declarative file run by one shared engine. None is aimed at non-technical business users or bank-grade entitlements out of the box.

### Classic BI (Power BI, Tableau)

Strong for type 3. Weak for types 4 and 5, and they create their own sprawl of workbooks. The manager's hint — "artifacts that are Power BI friendly" — suggests treating them as one output format, not the platform.

### Real-time (Deephaven)

Likely what "Deep Haven" on the call referred to. Built for live data in trading firms; dashboards are written in Python. Enterprise edition advertises audit logging and access controls, and lists pricing from $200K to $2M+ per year. A strong fit for type 5 only; a TechTarget review notes it lacks many standard BI features. These are mostly vendor claims and are not independently checked.

### Open-source BI (Superset, Metabase)

Self-service dashboards without per-user licences. Still one-dashboard-at-a-time, so they don't solve sprawl by themselves.

---

## Early takeaways

1. **No single product does all five types.** The proposal should be a thin platform over a shared spec, with existing tools plugged in as renderers.
2. **The semantic layer is the foundation.** Without one shared definition of each metric, AI-drafted dashboards can't be trusted and can't be deterministic. It is also the natural starting point for the "context graph" the manager described.
3. **Entitlements belong in the data layer.** If Snowflake applies the access rules, every renderer inherits them and no dashboard needs its own security code.
4. **The spec is the asset.** One spec can render as a table, chart, CSV, or Power BI artifact. Swapping renderers later costs little.
5. **Types 4 and 5 are the hard part.** A believable proposal says how actions and live data are handled, or says plainly that they are a later phase.

---

## D. Your dashboard inventory (yours to fill in)

List 8–10 dashboards or reports you've seen at work. **From memory only — no data, no screenshots, no client or account details.** Rough answers are fine.

| # | Nickname | What it shows | Who uses it | Built in | Type (1–5) | Data freshness | Any actions? | Why isn't it Power BI/Tableau? |
|---|----------|---------------|-------------|----------|------------|----------------|--------------|-------------------------------|
| 1 | AI assistant adoption analytics | Usage and feedback trends | Management | Tableau | 3 | Daily (likely) | No: view, filter, export | Already is; shows BI tools work for pure analytics |
| 2 | AI assistant feedback analysis | Individual questions, answers, ratings, source documents | Developers | Excel | 4 | Manual | Yes: categories, issue notes, comments | People annotate each row; a shared spreadsheet was the quickest way |
| 3 | Container vulnerability report | Findings, unique CVEs, affected packages | Developers | Scanner tool | 1 | Per scan | Mostly no; some users can start a scan | Comes from the scanning tool |
| 4 | Vulnerability remediation tracker | Finding, severity, status, due date | Risk | Excel | 4 | Manual | Yes: status, comments, target dates | It is a tracker: people update it, not only read it |
| 5 | Static code scan dashboard | Code findings, tickets, statuses | Developers | Vendor tool | 4 | Per scan | By role: manage finding status | Ships with the scanning tool |
| 6 | Infrastructure risk dashboard | Hosts, versions, deadlines, risk scores | Risk | Internal infrastructure platform | 3 | Daily (likely) | Mostly no; updates go through a separate workflow | Likely filtered by application ownership |
| 7 | Risk management dashboard | Risk deliverables, owners, dates, open issues, plans | Risk | Internal risk platform (case-management product, unverified) | 4 | On update (likely) | By role: update risk records and plans | Filtered by role and assigned records; plans are edited |
| 8 | PROD vs UAT comparison reports | Document values matched across environments, discrepancies | Developers | Script output | 1 | Per test run | Results edited or scripts rerun | One-off logic specific to the project |
| 9 | Storage utilization report | Directory sizes, mounts, notebook counts | Operations | Shell commands pasted into Excel | 1 | Manual | No | Simple query-and-list; nobody built it in BI |
| 10 | Release runbook dashboard | Deployment tasks, job status, start/end times | Operations | Enterprise runbook platform tied to the job scheduler (unverified) | 4 | Manual, per release | By role: update task status | Needs check-off during a release |
| 11 | Model accuracy report | Accuracy, submission success and failure, task aging | Business recipients (unconfirmed) | Multi-tab Excel, emailed automatically | 1 | Scheduled (unconfirmed) | No | A file in the inbox is what recipients asked for |
| 12 | Daily findings report | Vulnerability findings and remediation progress | Management, risk | Excel snapshot, circulated daily | 1 | Daily | No | Management wants a daily email, not a login |

Names are generic on purpose. Real project names and figures stay out of this file. "?" is still unknown. Entries marked "likely" are the work assistant's guesses, not confirmed facts.

**Patterns in this list**

- **Four of ten are the same thing: a remediation tracker** (#4, #5, #6, #7). Each is a list of findings with an owner, a severity, a status and a due date. One spec template could replace all four.
- **Three are plain extracts** (#3, #8, #9): run a query or script, list the result. These are the cheapest to replace.
- **A new reason for sprawl: the dashboard ships with a tool** (#3, #5). Every scanner or vendor product brings its own screen. The platform answer is to pull the tool's data into the shared layer, not to rebuild the tool's screen.
- **Only one is pure analytics** (#1), and it is already in Tableau. That supports the view that BI tools cover analytics fine and the custom work is elsewhere.
- **Two of ten are shared Excel files** (#2, #4), updated by hand. Spreadsheets are part of the sprawl: they are dashboards nobody counts, with no access control and no audit trail.
- **Six of ten let users change something** (#2, #4, #5, #7, #8, #10). Most "dashboards" here are really small data-entry tools. A read-only platform would replace fewer than half of them, so the spec needs editable fields (status, comment, date) from the first version.
- **Half are refreshed manually or per run.** Nobody here needs live data. Freshness is a smaller problem in this sample than editing is.
- **Per-user filtering is unconfirmed.** It looks possible on five and absent on the shared files.
- **Five of twelve are Excel** (#2, #4, #9, #11, #12). Excel is the most common "dashboard tool" in this sample, ahead of every BI product.
- **Emailed snapshots are their own pattern** (#11, #12). The reader never opens a dashboard; a file arrives. The platform needs scheduled delivery by email as a renderer, or these will stay as hand-built spreadsheets.
- **Two sit inside internal platforms** (#6, #7). Like vendor tools, each platform brings its own screens. These are candidates for pulling data out, not for rebuilding.
- **Gap (still open):** asking for business-facing dashboards returned the same list. All twelve are technology and risk dashboards. The manager's examples were business-facing (wealth management operations). Add two or three of those if you know any.

Also useful if you know it:
- Roughly how many dashboards your current area has in total
- Which ones nobody seems to use any more
- Which ones cause the most change requests

---

## Open questions for the manager

1. Is Snowflake the target home for all dashboard data, or only some of it?
2. Does the bank already have a semantic layer or metric catalogue anywhere?
3. How are entitlements enforced today — per application, or centrally?
4. Is there usage data on existing dashboards (to find ones to retire outright)?
5. Are types 4 and 5 in scope for the first version?

---

## Sources

- Snowflake: Semantic View Autopilot — https://www.snowflake.com/en/blog/semantic-view-autopilot/
- Snowflake release note: Power BI ingestion GA — https://docs.snowflake.com/release-notes/2026/other/2026-08-18-semantic-views-power-bi-ingestion-ga
- Snowflake: OSI specs finalized — https://www.snowflake.com/en/blog/open-semantic-interchanges-specs-finalized/
- Apache Ossie updates — https://ossie.apache.org/updates/
- Atlan: What is Open Semantic Interchange — https://atlan.com/know/ai-agent/semantic-layer/what-is-open-semantic-interchange/
- Evidence vs Lightdash comparison — https://www.modern-datatools.com/compare/evidence-vs-lightdash
- Deephaven Enterprise — https://deephaven.io/enterprise/
- Deephaven: scaling trading dashboards — https://deephaven.io/blog/2026/01/20/trading-dashboard-enterprise-features/
- TechTarget on Deephaven — https://techtarget.com/searchdatamanagement/news/252509237/Deephaven-extends-real-time-streaming-data-platform
