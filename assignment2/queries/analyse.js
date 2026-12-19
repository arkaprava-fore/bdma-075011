// Run in mongosh from assignment2/. Use a dedicated database.
const fs = require("fs");
const audit = JSON.parse(fs.readFileSync("results/source_counts.json", "utf8"));
const projectDb = db.getSiblingDB("bdma_075011_cfpb_a2");
const stagingName = "complaints_load_" + new ObjectId().toHexString();
const staging = projectDb.getCollection(stagingName);
const start = new Date("2025-01-01T00:00:00Z");
const end = new Date("2026-01-01T00:00:00Z");
const period = { date_received: { $gte: start, $lt: end }, product: "Credit card" };
const minComplaints = 250;
const expected = audit.checks.cleaned_rows;

function check(actual, expectedValue, label) {
    if (actual !== expectedValue) {
        throw new Error(label + ": MongoDB " + actual + ", CSV " + expectedValue);
    }
}

function percent(numerator, denominator) {
    return denominator ? Number((100 * numerator / denominator).toFixed(4)) : null;
}

try {
    const lines = fs.readFileSync("work/clean.ndjson", "utf8").trimEnd().split("\n");
    check(lines.length, expected, "Prepared row count");
    for (let offset = 0; offset < lines.length; offset += 2000) {
        const batch = lines.slice(offset, offset + 2000).map(line => {
            const doc = JSON.parse(line);
            doc.date_received = new Date(doc.date_received);
            if (doc.date_sent !== null) doc.date_sent = new Date(doc.date_sent);
            return doc;
        });
        staging.insertMany(batch);
    }
    check(staging.countDocuments({}), expected, "Loaded collection");
    check(staging.countDocuments(period), expected, "Product and date scope");
    const schema = {
        required: ["_id", "date_received", "date_sent", "product", "subproduct",
                   "issue", "company", "timely"],
        properties: {
            _id: { bsonType: "string", pattern: "^[1-9][0-9]*$" },
            date_received: { bsonType: "date" },
            date_sent: { bsonType: ["date", "null"] },
            product: { enum: ["Credit card"] },
            subproduct: { enum: ["General-purpose credit card or charge card", "Store credit card", null] },
            issue: { bsonType: ["string", "null"] },
            company: { bsonType: ["string", "null"] },
            timely: { bsonType: ["bool", "null"] },
        },
    };
    check(staging.countDocuments({ $nor: [{ $jsonSchema: schema }] }), 0, "Malformed documents");
    staging.renameCollection("complaints", true);
} finally {
    if (projectDb.getCollectionNames().includes(stagingName)) staging.drop();
}

const complaints = projectDb.getCollection("complaints");
const issueCounts = complaints.aggregate([
    { $match: period },
    { $group: { _id: "$issue", complaints: { $sum: 1 } } },
    { $sort: { complaints: -1, _id: 1 } },
    { $project: { _id: 0, issue: "$_id", complaints: 1,
                  share_pct: { $round: [{ $multiply: [{ $divide: ["$complaints", expected] }, 100] }, 4] } } },
]).toArray();
const expectedIssues = new Map(audit.issue_counts.map(row => [row.issue, row.complaints]));
check(issueCounts.length, expectedIssues.size, "Distinct issue buckets");
for (const row of issueCounts) check(row.complaints, expectedIssues.get(row.issue), "Issue " + row.issue);
check(issueCounts.reduce((total, row) => total + row.complaints, 0), expected, "Issue total");

const responses = [
    ["on_time", true], ["late", false], ["unknown", null],
].map(([status, value]) => {
    const count = complaints.countDocuments({ ...period, timely: value });
    check(count, audit.response_counts[status], status + " status");
    return [status, count];
});
const responseCounts = Object.fromEntries(responses);
check(responses.reduce((total, row) => total + row[1], 0), expected, "Response total");

const companyCounts = complaints.aggregate([
    { $match: { ...period, company: { $type: "string" }, timely: { $in: [true, false] } } },
    { $group: {
        _id: "$company",
        known: { $sum: 1 },
        late: { $sum: { $cond: [{ $eq: ["$timely", false] }, 1, 0] } },
    } },
    { $set: { late_rate: { $divide: ["$late", "$known"] } } },
    { $sort: { late_rate: -1, late: -1, _id: 1 } },
    { $project: { _id: 0, company: "$_id", known: 1, late: 1,
                  late_pct: { $round: [{ $multiply: ["$late_rate", 100] }, 4] } } },
]).toArray();
check(companyCounts.length, Object.keys(audit.company_counts).length, "Distinct company buckets");
for (const row of companyCounts) {
    const source = audit.company_counts[row.company];
    check(row.known, source?.known, "Known status for " + row.company);
    check(row.late, source?.late, "Late count for " + row.company);
}
const knownTotal = responseCounts.on_time + responseCounts.late;
const namedKnown = companyCounts.reduce((total, row) => total + row.known, 0);
const namedLate = companyCounts.reduce((total, row) => total + row.late, 0);
const ranked = companyCounts.filter(row => row.known >= minComplaints);
const results = {
    mongo_version: projectDb.version(),
    snapshot: audit.input,
    snapshot_sha256: audit.sha256,
    quality_checks: audit.checks,
    verified: { issue_buckets: issueCounts.length, company_buckets: companyCounts.length,
                valid_documents: expected, mismatches: 0 },
    issue_counts: issueCounts,
    response_counts: responseCounts,
    overall_late_pct: percent(responseCounts.late, knownTotal),
    missing_company_known: knownTotal - namedKnown,
    missing_company_late: responseCounts.late - namedLate,
    threshold: minComplaints,
    ranking_covered_known: ranked.reduce((total, row) => total + row.known, 0),
    ranking_covered_late: ranked.reduce((total, row) => total + row.late, 0),
    company_ranking: ranked,
    by_late_volume: [...companyCounts].sort((a, b) => b.late - a.late || b.known - a.known
        || a.company.localeCompare(b.company)).slice(0, 10),
    sensitivity: [100, minComplaints, 500].map(floor => {
        const included = companyCounts.filter(row => row.known >= floor);
        return { floor, companies: included.length, leaders: included.slice(0, 3) };
    }),
};
fs.mkdirSync("results", { recursive: true });
fs.writeFileSync("results/mongodb_results.json", JSON.stringify(results, null, 2) + "\n");
print("Verified " + expected + " complaints against the CSV. Results: results/mongodb_results.json");

print("\n=== MongoDB reconciliation ===");
printjson({ version: results.mongo_version, database: projectDb.getName(),
            collection: complaints.getName(), ...results.verified, ...results.response_counts });

print("\n=== BP1: Complaint issues by count ===");
for (const row of issueCounts.slice(0, 5)) {
    print(row.issue + " | " + row.complaints + " | " + row.share_pct.toFixed(2) + "%");
}

print("\n=== BP2: Company response timeliness ===");
print("Overall: " + responseCounts.late + " late / " + knownTotal + " known (" +
      results.overall_late_pct.toFixed(2) + "%)");
print("Minimum for rate ranking: " + minComplaints + " known responses");
for (const row of ranked.slice(0, 5)) {
    print(row.company + " | " + row.late + " late / " + row.known + " known | " +
          row.late_pct.toFixed(2) + "%");
}
print("Most late cases overall: " + results.by_late_volume[0].company + " | " +
      results.by_late_volume[0].late);
