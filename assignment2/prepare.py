"""Prepare the CFPB cohort and independently count the analysis populations."""

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path


FIELDS = [
    "Complaint ID", "Date received", "Date sent to company", "Product",
    "Sub-product", "Issue", "Company", "Timely response?",
]
START, END = date(2025, 1, 1), date(2026, 1, 1)
PRODUCT = "Credit card"
SUBPRODUCTS = {"General-purpose credit card or charge card", "Store credit card"}


def timestamp(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed.replace(tzinfo=parsed.tzinfo or timezone.utc).astimezone(timezone.utc)


def prepare(source, work, freeze):
    opener = gzip.open if source.suffix == ".gz" else Path.open
    checks = Counter(dict.fromkeys([
        "input_rows", "other_product", "out_of_period", "invalid_received_date",
        "candidate_rows", "malformed_id", "duplicate_id", "trimmed_rows",
        "missing_issue", "missing_company", "missing_timely_status", "invalid_timely_status",
        "unknown_subproduct", "invalid_sent_date", "sent_before_received_day", "cleaned_rows",
    ], 0))
    issues = Counter()
    companies = {}
    documents = {}
    frozen_rows = []

    with opener(source, "rt", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError("Input is missing required CFPB CSV headers.")
        for row in reader:
            checks["input_rows"] += 1
            original = {key: row[key] or "" for key in FIELDS}
            values = {key: value.strip() for key, value in original.items()}
            if values["Product"] != PRODUCT:
                checks["other_product"] += 1
                continue
            received = timestamp(values["Date received"])
            if received and not START <= received.date() < END:
                checks["out_of_period"] += 1
                continue
            checks["candidate_rows"] += 1
            if freeze:
                frozen_rows.append(original)
            checks["trimmed_rows"] += original != values
            if received is None:
                checks["invalid_received_date"] += 1
                continue
            complaint_id = values["Complaint ID"]
            if not (complaint_id.isascii() and complaint_id.isdecimal() and int(complaint_id) > 0):
                checks["malformed_id"] += 1
                continue
            issue = values["Issue"] or None
            company = values["Company"] or None
            timely = {"Yes": True, "No": False}.get(values["Timely response?"].capitalize())
            subproduct = values["Sub-product"]
            sent = timestamp(values["Date sent to company"])
            bad_sent_order = sent is not None and sent.date() < received.date()
            key = str(int(complaint_id))
            doc = {
                "_id": key, "date_received": received.isoformat(), "product": PRODUCT,
                "date_sent": sent.isoformat() if sent and not bad_sent_order else None,
                "subproduct": subproduct if subproduct in SUBPRODUCTS else None,
                "issue": issue, "company": company, "timely": timely,
            }
            if key in documents:
                if documents[key] != doc:
                    raise ValueError(f"Conflicting records for complaint ID {key}.")
                checks["duplicate_id"] += 1
                continue
            checks["missing_issue"] += issue is None
            checks["missing_company"] += company is None
            checks["missing_timely_status"] += not values["Timely response?"]
            checks["invalid_timely_status"] += bool(values["Timely response?"]) and timely is None
            checks["unknown_subproduct"] += subproduct not in SUBPRODUCTS
            checks["invalid_sent_date"] += sent is None
            checks["sent_before_received_day"] += bad_sent_order
            documents[key] = doc
            issues[issue] += 1
            if timely is not None and company:
                totals = companies.setdefault(company, {"known": 0, "late": 0})
                totals["known"] += 1
                totals["late"] += timely is False

    checks["cleaned_rows"] = len(documents)
    if not documents:
        raise ValueError("The input contained no usable 2025 credit card complaints.")
    if freeze:
        freeze.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(freeze, "wt", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, FIELDS)
            writer.writeheader()
            writer.writerows(frozen_rows)

    work.mkdir(parents=True, exist_ok=True)
    with (work / "clean.ndjson").open("w", encoding="utf-8", newline="\n") as handle:
        for doc in documents.values():
            handle.write(json.dumps(doc, ensure_ascii=False) + "\n")
    with source.open("rb") as handle:
        source_sha256 = hashlib.file_digest(handle, "sha256").hexdigest()
    audit = {
        "input": source.name,
        "sha256": source_sha256,
        "checks": dict(checks),
        "issue_counts": [{"issue": key, "complaints": value} for key, value in issues.items()],
        "response_counts": {status: sum(doc["timely"] is flag for doc in documents.values())
                            for status, flag in [("on_time", True), ("late", False), ("unknown", None)]},
        "company_counts": companies,
    }
    results = Path("results")
    results.mkdir(exist_ok=True)
    (results / "source_counts.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--freeze", type=Path, help="Write the source cohort's selected fields as CSV.gz.")
    prepare_args = parser.parse_args()
    prepare(prepare_args.source, Path("work"), prepare_args.freeze)
