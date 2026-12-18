// Dark Batch - Step 2: profile the raw staging data.
// Connect to the staging database and run this file, e.g.:
//   mongosh "mongodb://127.0.0.1:27017/dark_batch_staging" scripts/02_profile_staging.js
//
// This only reads/reports - it does not change any data. It records row
// counts and basic shape checks before cleaning, so the before/after
// comparison in the data-quality log has a real "before" baseline.

const collections = [
  "customers", "products", "dark_stores", "suppliers", "riders",
  "purchase_orders", "inventory_batches", "inventory_movements",
  "orders", "payments", "deliveries", "returns_refunds",
];

print(`Profiling database: ${db.getName()}\n`);

const report = [];
for (const name of collections) {
  const coll = db.getCollection(name);
  const count = coll.countDocuments();
  const sample = coll.findOne();
  const fieldNames = sample ? Object.keys(sample) : [];
  report.push({ collection: name, count: count, sample_fields: fieldNames });
  print(`${name}: ${count} documents, fields=[${fieldNames.join(", ")}]`);
}

print("\n=== Summary ===");
printjson(report.map(r => ({ collection: r.collection, count: r.count })));
