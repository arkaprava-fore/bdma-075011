// Dark Batch - load the SEPARATELY LABELLED test fixture (deliberately
// malformed records) into its own sandbox database, dark_batch_test_fixture.
// This is never merged into dark_batch_staging or dark_batch. It exists
// solely so 04_data_quality_checks.js can be run against it to prove each
// check actually catches the problem it claims to catch.
//
// Run: mongosh scripts/00_load_test_fixture.js

const FIXTURE_DB = "dark_batch_test_fixture";
const DATA_DIR = "data/test_fixture";

const collections = [
  "customers", "products", "dark_stores", "suppliers", "purchase_orders",
  "inventory_batches", "inventory_movements", "orders", "payments", "returns_refunds",
];

const fs = require("fs");

print(`Dropping existing database '${FIXTURE_DB}' (if any) for a predictable rerun...`);
db = db.getSiblingDB(FIXTURE_DB);
db.dropDatabase();

const manifest = JSON.parse(fs.readFileSync(`${DATA_DIR}/_fixture_manifest.json`, "utf8"));
print("\n" + manifest.label + "\n");

let total = 0;
for (const name of collections) {
  const docs = EJSON.parse(fs.readFileSync(`${DATA_DIR}/${name}.json`, "utf8"));
  if (docs.length === 0) continue;
  const result = db.getCollection(name).insertMany(docs, { ordered: true });
  const n = Object.keys(result.insertedIds).length;
  total += n;
  print(`  loaded ${name}: ${n} documents`);
}
print(`Total fixture documents inserted into ${FIXTURE_DB}: ${total}`);
print("\nSeeded issues this fixture is designed to trip:");
manifest.seeded_issues.forEach(s => print("  - " + s));
