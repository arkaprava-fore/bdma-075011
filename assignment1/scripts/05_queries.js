// Dark Batch - Step 5: required query set against the clean database.
// Run: mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts/05_queries.js
//
// NOTE ON "NOW": the dataset is a SNAPSHOT taken at the end of the
// simulated window (2026-06-30 end of day) - the daily expiry sweep already
// flips any batch whose expiry_at fell on or before that moment to
// status='expired', so by construction no batch that expired *during* the
// simulated period still shows status='active' in this export. The only
// batches genuinely still active in the final snapshot are ones received
// close to the end of the window, whose expiry falls after it. "Expiring
// soon" is therefore necessarily relative to the dataset's own snapshot
// date, not an arbitrary mid-window date - using the real wall-clock date
// (now, in late 2026) would also be wrong, since the whole simulated period
// is already in the past relative to today.
const REFERENCE_NOW = new Date("2026-06-30T00:00:00Z");

print("================ Q1: Creation / insertion ================");
print("Input: a brand-new customer signing up.");
print("Logic: plain insertOne into customers.");
const insertResult = db.customers.insertOne({
  _id: "CUSTDEMO1",
  name: "Demo Query Customer",
  phone: "+91-9999999999",
  email: "demo.query.customer@example-mail.com",
  registered_at: new Date(),
  status: "active",
  addresses: [{
    address_id: "ADDR1", label: "home", line1: "Demo Lane 1",
    locality: "Connaught Place", city: "Delhi", pincode: "110001",
    lat: 28.6315, lng: 77.2167, is_default: true,
  }],
});
print("Expected output: acknowledged insert with the new _id.");
printjson(insertResult);
print("Takeaway: creation commands are ordinary insertOne/insertMany calls; no special handling needed.\n");

print("================ Q2: Filter + projection + sort + count ================");
print("Input: all active products in the 'Dairy' category.");
print("Eligible records: products.category == 'Dairy' and is_active == true.");
print("Logic: find with a filter, project only the fields a shopper needs, sort by price ascending.");
const dairy = db.products.find(
  { category: "Dairy", is_active: true },
  { _id: 1, name: 1, pack_size: 1, unit_price_paise: 1 }
).sort({ unit_price_paise: 1 }).toArray();
print(`Expected output: ${dairy.length} dairy products, cheapest first.`);
printjson(dairy);
print(`Count check: db.products.countDocuments({category:"Dairy"}) = ${db.products.countDocuments({ category: "Dairy" })}`);
print("Takeaway: category is a flat field on products, so this is a single-collection filter with no joins.\n");

print("================ Q3: Expiring inventory by store ================");
print(`Input: reference time ${REFERENCE_NOW.toISOString()} (the dataset's own snapshot date), window = next 10 days.`);
print("Eligible records: inventory_batches with status='active' and expiry_at between now and now+10 days.");
print("Logic: filter + group by store_id to roll up batch counts and total units per store.");
const expiringWindowEnd = new Date(REFERENCE_NOW.getTime() + 10 * 24 * 60 * 60 * 1000);
const expiringByStore = db.inventory_batches.aggregate([
  { $match: { status: "active", expiry_at: { $gte: REFERENCE_NOW, $lt: expiringWindowEnd } } },
  { $group: { _id: "$store_id", batches_expiring: { $sum: 1 }, units_at_risk: { $sum: "$current_units" } } },
  { $sort: { units_at_risk: -1 } },
  { $lookup: { from: "dark_stores", localField: "_id", foreignField: "_id", as: "store" } },
  { $unwind: "$store" },
  { $project: { _id: 0, store_id: "$_id", store_name: "$store.name", batches_expiring: 1, units_at_risk: 1 } },
]).toArray();
print("Expected output: one row per store with at-risk batch/unit counts for the next 10 simulated days.");
printjson(expiringByStore);
print("Takeaway: this is the kind of query a store manager would check daily to prioritise FEFO sell-through or write-offs.\n");

print("================ Q4: Cancelled orders ================");
print("Input: every order whose lifecycle ended in cancellation.");
print("Eligible records: orders.status == 'cancelled'.");
print("Logic: filter + projection of the cancellation reason/time + sort by most recent first.");
const cancelled = db.orders.find(
  { status: "cancelled" },
  { _id: 1, store_id: 1, order_total_paise: 1, cancellation: 1 }
).sort({ "cancellation.cancelled_at": -1 }).limit(10).toArray();
const cancelledCount = db.orders.countDocuments({ status: "cancelled" });
print(`Expected output: total cancelled = ${cancelledCount}; showing the 10 most recent below.`);
printjson(cancelled);
print("Takeaway: cancellation.reason distinguishes 'payment failed' from 'customer cancelled after payment', which matters for refund handling.\n");

print("================ Q5: Relationship-aware query (embedded items + $lookup) ================");
print("Input: delivered orders, with each line item enriched with its live product name/category.");
print("Eligible records: orders.status == 'delivered', embedded items[] unwound one row per item.");
print("Logic: $unwind the embedded items array, then $lookup into products (a referenced collection) to join category info - demonstrates reading an embedded array alongside a referenced join in one pipeline.");
const enriched = db.orders.aggregate([
  { $match: { status: "delivered" } },
  { $limit: 5 },
  { $unwind: "$items" },
  { $lookup: { from: "products", localField: "items.product_id", foreignField: "_id", as: "product" } },
  { $unwind: "$product" },
  { $project: {
      _id: 0, order_id: "$_id", product_name: "$product.name", category: "$product.category",
      qty: "$items.qty", line_total_paise: "$items.line_total_paise",
  } },
]).toArray();
print("Expected output: one row per (order, item) pair with the item's product name/category joined in.");
printjson(enriched);
print("Takeaway: items/allocations are embedded because they're always read with their order; product category is referenced and joined only when a report needs it.\n");

print("================ Q6 (optional): Delivery SLA performance ================");
print("Input: all completed (status='delivered') delivery attempts.");
print("Eligible records: deliveries.status == 'delivered'.");
print("Logic: compute on-time vs late by comparing delivered_in_minutes to sla_minutes_target, group by store.");
const slaByStore = db.deliveries.aggregate([
  { $match: { status: "delivered" } },
  { $project: {
      store_id: 1,
      on_time: { $lte: ["$delivered_in_minutes", "$sla_minutes_target"] },
  } },
  { $group: {
      _id: "$store_id",
      delivered: { $sum: 1 },
      on_time: { $sum: { $cond: ["$on_time", 1, 0] } },
  } },
  { $project: { _id: 0, store_id: "$_id", delivered: 1, on_time: 1,
                on_time_pct: { $round: [{ $multiply: [{ $divide: ["$on_time", "$delivered"] }, 100] }, 1] } } },
  { $sort: { on_time_pct: -1 } },
]).toArray();
print("Expected output: one row per store with delivered count and on-time %.");
printjson(slaByStore);
print("Takeaway: optional once the assessed work is complete, included here as it reuses the same deliveries collection with no extra modelling.\n");
