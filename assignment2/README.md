# 2025 U.S. credit card complaint analysis

**Arkaprava Dey · 075011 · BDA Section K · BDMA Assignment 2**

This study uses 89,978 credit card complaints received by the Consumer Financial Protection Bureau (CFPB) from January 1 through December 31, 2025. It examines which issues the product team should prioritise and which responding companies merit a review of response timeliness.

## Business problems

| ID | Stakeholder | Decision | Population and metric | Fields |
| --- | --- | --- | --- | --- |
| BP1 | Credit card product operations lead | Which issue categories should be investigated first? | All 89,978 cleaned complaints. Count each issue and divide by the total to calculate its share. | `date_received`, `product`, `issue` |
| BP2 | Complaint operations lead | Which responding companies merit a review of their response process? | Cleaned complaints with a company name and a known response status. Divide untimely responses by all known responses for each company. Rank companies with at least 250 qualifying complaints and show absolute late volume alongside the rate. | `date_received`, `product`, `company`, `timely` |

## Source and scope

The CFPB makes its published complaint data freely available to use and analyse. The [filtered CFPB explorer](https://www.consumerfinance.gov/data-research/consumer-complaints/search/?date_received_max=2025-12-31&date_received_min=2025-01-01&product=Credit%20card) displayed 89,978 matches and exported 89,978 rows on 19 December 2026 IST. The archived [CSV snapshot](data/cfpb_2025_credit_card.csv.gz) preserves the eight source columns used here. See the [publication and use terms](https://www.consumerfinance.gov/data-research/consumer-complaints/) and [CFPB field reference](https://cfpb.github.io/api/ccdb/fields.html).

Original CFPB export SHA-256 is `743f0540277f611052863d2f4d3c39ef6750c05b534ab32b1077b08a0fb686ae`. The [source counts](results/source_counts.json) record the hash of the archived input used to reproduce the analysis.

One record represents one published complaint, identified by the CFPB complaint ID. One company and one issue can appear on many complaints. The MongoDB collection stores those source labels directly in each complaint so both analyses can group complaints without joins. Company labels are kept as published apart from trimming surrounding whitespace. Company names are not rolled up to corporate parents. The snapshot excludes unused export columns, including ZIP code and demographic tags.

| Field | BSON type | Meaning and allowed values |
| --- | --- | --- |
| `_id` | String | Unique positive CFPB complaint ID represented as digits. Required. |
| `date_received` | Date | CFPB receipt timestamp in UTC. Required and within calendar year 2025. |
| `date_sent` | Date or null | Timestamp when CFPB forwarded the complaint to the company. A missing, invalid, or earlier UTC calendar day is recorded as null. |
| `product` | String | CFPB product label. Always `Credit card`. |
| `subproduct` | String or null | `General-purpose credit card or charge card` or `Store credit card`. Other or missing values are logged and stored as null. |
| `issue` | String or null | Issue selected by the consumer. A missing label forms a separate bucket in BP1. |
| `company` | String or null | Company named in the complaint as published by CFPB. Missing company names are excluded from company rankings and counted separately. |
| `timely` | Boolean or null | CFPB's response flag. `Yes` becomes `true` and `No` becomes `false`. Other or missing values become null and are excluded from rate denominators. |

The following document is from the prepared snapshot. MongoDB stores the dates as BSON dates and preserves the complaint ID as the document key.

```javascript
{
  _id: "15163679",
  date_received: ISODate("2025-08-08T22:18:18Z"),
  date_sent: ISODate("2025-08-08T22:50:04Z"),
  product: "Credit card",
  subproduct: "General-purpose credit card or charge card",
  issue: "Other features, terms, or problems",
  company: "AMERICAN EXPRESS COMPANY",
  timely: true
}
```

## Preparation and verification

| Check | Before and after |
| --- | --- |
| Source and scope | 89,978 input rows and 89,978 rows in the 2025 credit card scope. |
| Complaint ID | 0 invalid IDs and 0 duplicates. The script drops identical repeats and stops on conflicts. |
| Completeness and categories | 0 missing issue or company labels, 0 unknown card sub-products and 0 missing or invalid response flags. |
| Dates and plausibility | 0 invalid date values and 0 forwarding dates earlier than the receipt date at UTC calendar-day precision. |
| Cleaning trail | 89,978 source rows and 89,978 cleaned documents. No rows needed exclusion and no strings needed trimming. Dates and response flags were converted to BSON-friendly types. |
| Reconciliation targets | 15 issue buckets sum to 89,978. Response counts are 89,633 timely + 345 untimely + 0 unknown. 534 company buckets sum to 89,978 known responses and 345 untimely cases. |

The [source counts](results/source_counts.json) are calculated in Python directly from the checked CSV. The MongoDB script independently groups the imported documents and compares every issue count, company denominator and late count against those values before saving its output.

## Reproduce

Run from the repository root on Windows with Python 3.11 or later, `mongod` and `mongosh` on PATH. This command starts a local MongoDB instance for the assignment and stops it after the run.

```powershell
pwsh -File assignment2/run-local.ps1
```

For an existing MongoDB server, run the preparation and analysis explicitly. The script refreshes the `complaints` collection in the dedicated `bdma_075011_cfpb_a2` database after validating the replacement collection.

```powershell
cd assignment2
python prepare.py data/cfpb_2025_credit_card.csv.gz
mongosh 'mongodb://127.0.0.1:27017' --quiet --file queries/analyse.js
```

To use Atlas, pass your URI securely from an environment variable and keep credentials outside Git. To test a newer CFPB export, use the link above, download the filtered CSV and pass its path to `prepare.py`. The CFPB updates the database regularly, so a new export can differ from the archived snapshot.

**Pipeline order.** BP1 matches product and period, groups by issue, sorts by count and divides by the reconciled scope total. BP2 matches the period and eligible company/status records, groups by company, counts known and late responses using a conditional sum, sorts the unrounded rate and displays percentages. The script applies the complaint floor after aggregation because it is a threshold on company totals.

**Verification status.** The local run completed on MongoDB 9.0.8 and verified 89,978 documents, 15 issue buckets and 534 company buckets against the archived input with zero mismatches. The [MongoDB results](results/mongodb_results.json) contain the reconciliation, issue totals, company rankings and threshold sensitivity. DuckDB independently reproduced the reported figures.

The [reference results](results/reference_results.json) preserve the DuckDB cross-check, including complaint and late-case coverage at each volume floor. Run `python assignment2/verify-reference.py` from the repository root with DuckDB installed to regenerate them. The [report](075011_ArkapravaDey_Assignment2_Report.pdf) and [chart figures](results/charts/README.md) use those independently verified results.

| Submission evidence | Location |
| --- | --- |
| Runnable MongoDB validation and aggregation queries | [queries/analyse.js](queries/analyse.js) |
| Machine-readable MongoDB results and rankings | [results/mongodb_results.json](results/mongodb_results.json) |
| Local mongosh execution transcript | [results/screenshots/](results/screenshots/README.md) |
| BP1 complaint issues and BP2 response timeliness charts | [results/charts/](results/charts/README.md) |

## BP1 · Purchase disputes are the first workflow to review

| Consumer-selected issue | Complaints | Share of all complaints |
| --- | ---: | ---: |
| Problem with a purchase shown on your statement | 19,810 | 22.02% |
| Incorrect information on your report | 13,735 | 15.26% |
| Getting a credit card | 10,805 | 12.01% |
| Problem with a company's investigation into an existing problem | 10,126 | 11.25% |
| Other features, terms, or problems | 8,416 | 9.35% |

Start with the purchase-dispute intake and investigation workflow. Sample cases in the top category to identify where case routing, evidence requests or status communication could improve. The complaint label identifies a topic for review. The underlying cause requires case-level evidence.

## BP2 · Review high rates and high case volumes

The cohort had **345 untimely responses out of 89,978 known responses (0.38%)**. A floor of 250 known responses places 31 companies in the main ranking, covering 84,228 of 89,978 known responses (93.61%) and 153 of 345 late responses (44.35%). At that floor one late case changes the rate by at most 0.4 percentage points.

| Company | Known responses | Untimely responses | Untimely rate |
| --- | ---: | ---: | ---: |
| Block, Inc. | 530 | 42 | 7.92% |
| AMERICAN EXPRESS COMPANY | 4,714 | 51 | 1.08% |
| Self Financial Inc. | 310 | 2 | 0.65% |
| Avant Holding Company, Inc. | 339 | 2 | 0.59% |
| CLGF Holdco 1, LLC | 1,006 | 5 | 0.50% |

Review Block's response workflow first by rate, and use American Express as the first case-volume review because it has the most untimely responses in absolute terms. Track late cases below the ranking floor as well since those companies account for 192 of the 345 cases.

| Minimum known responses | Companies ranked | Highest observed rate |
| ---: | ---: | --- |
| 100 | 47 | Klarna AB, 25 of 168 (14.88%) |
| 250 | 31 | Block, Inc., 42 of 530 (7.92%) |
| 500 | 21 | Block, Inc., 42 of 530 (7.92%) |

## Limitations

The public CFPB complaint records cover published cases that were sent to companies for a response. Complaint shares cannot establish incidence among all cardholders. The product filter also includes complaints about organizations such as credit bureaus, so BP2 compares the company names in the CFPB data. The response flag measures CFPB-reported timeliness. It does not record elapsed resolution time or whether the consumer's underlying issue was resolved. The ranking is descriptive and can change with the volume floor, case mix, or publication updates.

**AI disclosure.** I used ChatGPT Codex to help design the workflow, prepare the data, draft the MongoDB pipelines and document the findings.
