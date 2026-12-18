// Dark Batch - Step 1: load raw Extended JSON files into the staging database.
// Run: mongosh scripts/01_load_staging.js
//
// Staging holds the raw, immutable generator output exactly as produced.
// It is never modified in place; cleaning happens in a separate pass into
// the `dark_batch` (clean/analysis-ready) database. Re-running this script
// drops and recreates the staging database each time, so reruns are safe
// and predictable.

const STAGING_DB = "dark_batch_staging";
const DATA_DIR = "data/raw";

const collections = [
  "customers", "products", "dark_stores", "suppliers", "riders",
  "purchase_orders", "inventory_batches", "inventory_movements",
  "orders", "payments", "deliveries", "returns_refunds",
];

const fs = require("fs");

print(`Dropping existing database '${STAGING_DB}' (if any) for a predictable rerun...`);
db = db.getSiblingDB(STAGING_DB);
db.dropDatabase();

let totalInserted = 0;
const report = [];

for (const name of collections) {
  const path = `${DATA_DIR}/${name}.json`;
  const raw = fs.readFileSync(path, "utf8");
  const docs = EJSON.parse(raw);
  if (docs.length === 0) {
    report.push({ collection: name, inserted: 0 });
    continue;
  }
  const result = db.getCollection(name).insertMany(docs, { ordered: true });
  const inserted = Object.keys(result.insertedIds).length;
  totalInserted += inserted;
  report.push({ collection: name, inserted: inserted });
  print(`  loaded ${name}: ${inserted} documents`);
}

print("\n=== Staging load summary ===");
printjson(report);
print(`Total documents inserted into ${STAGING_DB}: ${totalInserted}`);
