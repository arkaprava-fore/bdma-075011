"""Cross-check the frozen CFPB input using DuckDB independently of prepare.py."""

import json
from hashlib import sha256
from pathlib import Path

import duckdb


root = Path(__file__).resolve().parent
source = root / "data" / "cfpb_2025_credit_card.csv.gz"
expect = json.loads((root / "results" / "source_counts.json").read_text(encoding="utf-8"))
if sha256(source.read_bytes()).hexdigest() != expect["sha256"]:
    raise ValueError("The archived snapshot differs from the prepared source.")

con = duckdb.connect()
con.execute("SET TimeZone='UTC'")
con.read_csv(str(source), header=True, all_varchar=True).create_view("raw")
con.execute(
    '''
    CREATE VIEW cohort AS
    SELECT "Complaint ID" AS id, "Issue" AS issue, "Company" AS company,
           "Timely response?" AS timely
    FROM raw
    WHERE "Product" = 'Credit card'
      AND TRY_CAST("Date received" AS TIMESTAMPTZ) >= TIMESTAMPTZ '2025-01-01 00:00:00+00'
      AND TRY_CAST("Date received" AS TIMESTAMPTZ) < TIMESTAMPTZ '2026-01-01 00:00:00+00'
    '''
)
total, unique = con.execute("SELECT COUNT(*), COUNT(DISTINCT id) FROM cohort").fetchone()
issues = con.execute(
    "SELECT issue, COUNT(*) AS complaints FROM cohort GROUP BY issue ORDER BY complaints DESC, issue"
).fetchall()
companies = con.execute(
    '''
    SELECT company, COUNT(*) AS known, COUNT(*) FILTER (WHERE timely = 'No') AS late
    FROM cohort
    WHERE company IS NOT NULL AND company <> '' AND timely IN ('Yes', 'No')
    GROUP BY company
    ORDER BY late::DOUBLE / known DESC, late DESC, company
    '''
).fetchall()
responses = dict(con.execute("SELECT timely, COUNT(*) FROM cohort GROUP BY timely").fetchall())
expected_issues = {row["issue"]: row["complaints"] for row in expect["issue_counts"]}
company_totals = {company: {"known": known, "late": late} for company, known, late in companies}
response_totals = {"on_time": responses.get("Yes", 0), "late": responses.get("No", 0)}
response_totals["unknown"] = total - sum(response_totals.values())
if (
    total != expect["checks"]["cleaned_rows"]
    or unique != total
    or dict(issues) != expected_issues
    or company_totals != expect["company_counts"]
    or response_totals != expect["response_counts"]
):
    raise ValueError("DuckDB reference results do not reconcile with the prepared source.")

def company_row(row):
    name, known, late = row
    return {"company": name, "known": known, "late": late, "late_pct": 100 * late / known}


sensitivity = []
for floor in (100, 250, 500):
    eligible = [row for row in companies if row[1] >= floor]
    sensitivity.append({
        "floor": floor, "companies": len(eligible),
        "known": sum(row[1] for row in eligible), "late": sum(row[2] for row in eligible),
        "leader": company_row(eligible[0]),
    })

result = {
    "engine": f"DuckDB {duckdb.__version__}",
    "snapshot_sha256": expect["sha256"],
    "verified": {"documents": total, "issue_buckets": len(issues), "company_buckets": len(companies), "mismatches": 0},
    "response_counts": response_totals,
    "issue_counts": [
        {"issue": issue, "complaints": count, "share_pct": 100 * count / total} for issue, count in issues
    ],
    "rate_ranking_250": [company_row(row) for row in companies if row[1] >= 250],
    "by_late_volume": [company_row(row) for row in sorted(companies, key=lambda row: (-row[2], -row[1], row[0]))[:10]],
    "sensitivity": sensitivity,
}
(root / "results" / "reference_results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(f"Verified {total:,} complaints, {len(issues)} issues and {len(companies)} companies using DuckDB.")
