// Dark Batch - Step 4: data quality checks.
//
// Runs 11 checks (duplicate IDs, nulls, type mismatches, inconsistent
// categories, invalid ranges/dates, broken references, mismatched
// store/SKU allocations, expired allocations, negative available stock,
// unreconciled stock totals, unreconciled payment/refund totals) against
// whichever database this mongosh session is connected to.
//
// Usage:
//   mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts/04_data_quality_checks.js
//   mongosh "mongodb://127.0.0.1:27017/dark_batch_test_fixture" scripts/04_data_quality_checks.js
//
// Set APPLY_TREATMENT=true (via --eval) to also apply the documented fix for
// each problem found and report the after-treatment count, e.g.:
//   mongosh --eval 'var APPLY_TREATMENT=true' "mongodb://127.0.0.1:27017/dark_batch_test_fixture" scripts/04_data_quality_checks.js

if (typeof APPLY_TREATMENT === "undefined") { var APPLY_TREATMENT = false; }

if (APPLY_TREATMENT && db.getName() !== "dark_batch_test_fixture") {
  throw new Error("Treatment is restricted to the disposable test fixture.");
}

print(`Running data quality checks against: ${db.getName()}  (APPLY_TREATMENT=${APPLY_TREATMENT})\n`);

const CATEGORY_ENUM = ["Dairy", "Fruits & Vegetables", "Snacks", "Beverages",
  "Personal Care", "Household", "Bakery", "Frozen", "Staples"];

const results = [];

function logRule(rule, before, treatment, after, examples) {
  results.push({ rule, before_count: before, treatment, after_count: after,
                 examples: (examples || []).slice(0, 5) });
  print(`[${rule}] before=${before}  after=${after}  — ${treatment}`);
}

// ---- 1. duplicate IDs (duplicate (purchase_order_id, po_line_index) receipts) ----
(function () {
  const dups = db.inventory_batches.aggregate([
    { $group: { _id: { po: "$purchase_order_id", line: "$po_line_index" },
                ids: { $push: "$_id" }, n: { $sum: 1 } } },
    { $match: { n: { $gt: 1 } } },
  ]).toArray();
  const before = dups.reduce((a, d) => a + d.n - 1, 0); // extra copies beyond the first
  const examples = dups.flatMap(d => d.ids);
  let after = before;
  const treatment = "Keep the earliest-received batch for each (purchase_order_id, po_line_index); delete later duplicate receipts.";
  if (APPLY_TREATMENT && dups.length > 0) {
    for (const d of dups) {
      const batchDocs = db.inventory_batches.find({ _id: { $in: d.ids } }).sort({ received_at: 1 }).toArray();
      const toDelete = batchDocs.slice(1).map(b => b._id);
      if (toDelete.length) db.inventory_batches.deleteMany({ _id: { $in: toDelete } });
    }
    const dups2 = db.inventory_batches.aggregate([
      { $group: { _id: { po: "$purchase_order_id", line: "$po_line_index" }, n: { $sum: 1 } } },
      { $match: { n: { $gt: 1 } } },
    ]).toArray();
    after = dups2.reduce((a, d) => a + d.n - 1, 0);
  }
  logRule("duplicate_ids", before, treatment, after, examples);
})();

// ---- 2. nulls in required fields ----
(function () {
  const checks = [
    { coll: "customers", field: "name" },
    { coll: "products", field: "name" },
  ];
  let before = 0, after = 0;
  const examples = [];
  for (const c of checks) {
    const q = {}; q[c.field] = null;
    const docs = db.getCollection(c.coll).find(q).toArray();
    before += docs.length;
    examples.push(...docs.map(d => `${c.coll}:${d._id}`));
  }
  const treatment = "Reject/quarantine records with null required fields; do not promote into the clean collection.";
  if (APPLY_TREATMENT) {
    for (const c of checks) {
      const q = {}; q[c.field] = null;
      db.getCollection(c.coll).deleteMany(q);
    }
    after = 0;
    for (const c of checks) {
      const q = {}; q[c.field] = null;
      after += db.getCollection(c.coll).countDocuments(q);
    }
  } else {
    after = before;
  }
  logRule("nulls_in_required_fields", before, treatment, after, examples);
})();

// ---- 3. type mismatches (unit_price_paise not numeric) ----
(function () {
  const docs = db.products.find({ unit_price_paise: { $type: "string" } }).toArray();
  const before = docs.length;
  const examples = docs.map(d => d._id);
  const treatment = "Cast numeric-looking strings to int; if not castable, quarantine the record.";
  let after = before;
  if (APPLY_TREATMENT) {
    for (const d of docs) {
      const n = parseInt(d.unit_price_paise, 10);
      if (!isNaN(n)) db.products.updateOne({ _id: d._id }, { $set: { unit_price_paise: n } });
      else db.products.deleteOne({ _id: d._id });
    }
    after = db.products.countDocuments({ unit_price_paise: { $type: "string" } });
  }
  logRule("type_mismatches", before, treatment, after, examples);
})();

// ---- 4. inconsistent / invalid categories ----
(function () {
  const docs = db.products.find({ category: { $nin: CATEGORY_ENUM } }).toArray();
  const before = docs.length;
  const examples = docs.map(d => d._id);
  const treatment = "Quarantine products whose category is outside the allowed catalog enum (needs manual categorisation).";
  let after = before;
  if (APPLY_TREATMENT) {
    db.products.deleteMany({ category: { $nin: CATEGORY_ENUM } });
    after = db.products.countDocuments({ category: { $nin: CATEGORY_ENUM } });
  }
  logRule("inconsistent_categories", before, treatment, after, examples);
})();

// ---- 5. invalid ranges / dates ----
(function () {
  const docs = db.inventory_batches.find({
    $or: [
      { $expr: { $lte: ["$expiry_at", "$received_at"] } },
      { current_units: { $lt: 0 } },
      { reserved_units: { $lt: 0 } },
    ],
  }).toArray();
  const before = docs.length;
  const examples = docs.map(d => d._id);
  const treatment = "Quarantine batches with expiry_at <= received_at or negative unit counts (corrupt receipt record).";
  let after = before;
  if (APPLY_TREATMENT) {
    const ids = docs.map(d => d._id);
    db.inventory_batches.deleteMany({ _id: { $in: ids } });
    after = db.inventory_batches.countDocuments({
      $or: [
        { $expr: { $lte: ["$expiry_at", "$received_at"] } },
        { current_units: { $lt: 0 } },
        { reserved_units: { $lt: 0 } },
      ],
    });
  }
  logRule("invalid_ranges_and_dates", before, treatment, after, examples);
})();

// ---- 6. broken references (order.customer_id not in customers) ----
(function () {
  const docs = db.orders.aggregate([
    { $lookup: { from: "customers", localField: "customer_id", foreignField: "_id", as: "cust" } },
    { $match: { cust: { $size: 0 } } },
  ]).toArray();
  const before = docs.length;
  const examples = docs.map(d => d._id);
  const treatment = "Quarantine orders whose customer_id does not resolve to an existing customer document.";
  let after = before;
  if (APPLY_TREATMENT) {
    const ids = docs.map(d => d._id);
    db.orders.deleteMany({ _id: { $in: ids } });
    after = db.orders.aggregate([
      { $lookup: { from: "customers", localField: "customer_id", foreignField: "_id", as: "cust" } },
      { $match: { cust: { $size: 0 } } },
    ]).toArray().length;
  }
  logRule("broken_references", before, treatment, after, examples);
})();

// ---- 7. mismatched store/SKU allocations ----
(function () {
  function findMismatches() {
    const orders = db.orders.find({}, { store_id: 1, items: 1 }).toArray();
    const batchIds = new Set();
    for (const o of orders) for (const it of o.items) for (const a of (it.allocations || [])) batchIds.add(a.batch_id);
    const batches = db.inventory_batches.find({ _id: { $in: Array.from(batchIds) } },
      { store_id: 1, product_id: 1 }).toArray();
    const batchById = {}; batches.forEach(b => batchById[b._id] = b);
    const bad = [];
    for (const o of orders) {
      for (const it of o.items) {
        for (const a of (it.allocations || [])) {
          const b = batchById[a.batch_id];
          if (b && (b.store_id !== o.store_id || b.product_id !== it.product_id)) {
            bad.push(o._id);
          }
        }
      }
    }
    return Array.from(new Set(bad));
  }
  const bad = findMismatches();
  const before = bad.length;
  const treatment = "Flag affected orders for manual reconciliation; do not trust their allocations for stock reporting.";
  let after = before;
  if (APPLY_TREATMENT) {
    db.orders.updateMany({ _id: { $in: bad } }, { $set: { _flagged_mismatched_allocation: true } });
    after = findMismatches().filter(id => {
      const o = db.orders.findOne({ _id: id });
      return !(o && o._flagged_mismatched_allocation);
    }).length;
  }
  logRule("mismatched_store_sku_allocations", before, treatment, after, bad);
})();

// ---- 8. expired allocations ----
(function () {
  function findExpired() {
    const orders = db.orders.find({}, { placed_at: 1, items: 1 }).toArray();
    const batchIds = new Set();
    for (const o of orders) for (const it of o.items) for (const a of (it.allocations || [])) batchIds.add(a.batch_id);
    const batches = db.inventory_batches.find({ _id: { $in: Array.from(batchIds) } }, { expiry_at: 1 }).toArray();
    const expiryById = {}; batches.forEach(b => expiryById[b._id] = b.expiry_at);
    const bad = [];
    for (const o of orders) {
      for (const it of o.items) {
        for (const a of (it.allocations || [])) {
          const exp = expiryById[a.batch_id];
          if (exp && exp <= o.placed_at) bad.push(o._id);
        }
      }
    }
    return Array.from(new Set(bad));
  }
  const bad = findExpired();
  const before = bad.length;
  const treatment = "Flag affected orders: an order should never be allocated from a batch that had already expired at order time.";
  let after = before;
  if (APPLY_TREATMENT) {
    db.orders.updateMany({ _id: { $in: bad } }, { $set: { _flagged_expired_allocation: true } });
    after = findExpired().filter(id => {
      const o = db.orders.findOne({ _id: id });
      return !(o && o._flagged_expired_allocation);
    }).length;
  }
  logRule("expired_allocations", before, treatment, after, bad);
})();

// ---- 9. negative available stock ----
(function () {
  const docs = db.inventory_batches.find({ $expr: { $gt: ["$reserved_units", "$current_units"] } }).toArray();
  const before = docs.length;
  const examples = docs.map(d => d._id);
  const treatment = "Clamp reserved_units to current_units and flag for inventory audit (reservation ledger is inconsistent).";
  let after = before;
  if (APPLY_TREATMENT) {
    for (const d of docs) {
      db.inventory_batches.updateOne({ _id: d._id }, { $set: { reserved_units: d.current_units } });
    }
    after = db.inventory_batches.countDocuments({ $expr: { $gt: ["$reserved_units", "$current_units"] } });
  }
  logRule("negative_available_stock", before, treatment, after, examples);
})();

// ---- 10. unreconciled stock totals (batch vs its own movement ledger) ----
(function () {
  function findUnreconciled() {
    const sums = db.inventory_movements.aggregate([
      { $group: { _id: "$batch_id", total: { $sum: "$qty_delta" } } },
    ]).toArray();
    const sumByBatch = {}; sums.forEach(s => sumByBatch[s._id] = s.total);
    const batches = db.inventory_batches.find({}, { current_units: 1 }).toArray();
    return batches.filter(b => (sumByBatch[b._id] || 0) !== b.current_units).map(b => b._id);
  }
  const bad = findUnreconciled();
  const before = bad.length;
  const treatment = "Recompute current_units from the movement ledger (ledger is the source of truth) and correct the stored value.";
  let after = before;
  if (APPLY_TREATMENT) {
    const sums = db.inventory_movements.aggregate([
      { $group: { _id: "$batch_id", total: { $sum: "$qty_delta" } } },
    ]).toArray();
    const sumByBatch = {}; sums.forEach(s => sumByBatch[s._id] = s.total);
    for (const id of bad) {
      db.inventory_batches.updateOne({ _id: id }, { $set: { current_units: sumByBatch[id] || 0 } });
    }
    after = findUnreconciled().length;
  }
  logRule("unreconciled_stock_totals", before, treatment, after, bad);
})();

// ---- 11. unreconciled payment/refund totals (over-refund) ----
(function () {
  function findOverrefunds() {
    const refundSums = db.returns_refunds.aggregate([
      { $match: { refund_status: "processed" } },
      { $group: { _id: "$payment_id", total: { $sum: "$refund_amount_paise" } } },
    ]).toArray();
    const bad = [];
    for (const r of refundSums) {
      const p = db.payments.findOne({ _id: r._id });
      if (p && r.total > p.amount_paise) bad.push(r._id);
    }
    return bad;
  }
  const bad = findOverrefunds();
  const before = bad.length;
  const treatment = "Cap cumulative processed refunds at the captured amount, preserving earlier refunds first and flagging adjustments.";
  let after = before;
  if (APPLY_TREATMENT) {
    for (const paymentId of bad) {
      const payment = db.payments.findOne({ _id: paymentId });
      let remaining = payment.amount_paise;
      const refunds = db.returns_refunds.find({
        payment_id: paymentId, refund_status: "processed",
      }).sort({ processed_at: 1, _id: 1 }).toArray();
      for (const refund of refunds) {
        const adjusted = Math.min(refund.refund_amount_paise, remaining);
        if (adjusted !== refund.refund_amount_paise) {
          db.returns_refunds.updateOne({ _id: refund._id }, { $set: {
            refund_amount_paise: adjusted,
            _original_refund_amount_paise: refund.refund_amount_paise,
            _flagged_refund_adjustment: true,
          } });
          print(`  refund adjusted: ${refund._id} ${refund.refund_amount_paise} -> ${adjusted} paise`);
        }
        remaining -= adjusted;
      }
    }
    after = findOverrefunds().length;
  }
  logRule("unreconciled_payment_totals", before, treatment, after, bad);
})();

print("\n=== Data quality check summary ===");
printjson(results);

const totalBefore = results.reduce((a, r) => a + r.before_count, 0);
const totalAfter = results.reduce((a, r) => a + r.after_count, 0);
print(`\nTotal issues found: ${totalBefore}  |  Unhandled findings: ${totalAfter}`);

const manualReview = db.orders.find({
  $or: [{ _flagged_mismatched_allocation: true }, { _flagged_expired_allocation: true }],
}, { _id: 1, _flagged_mismatched_allocation: 1, _flagged_expired_allocation: 1 })
  .sort({ _id: 1 }).toArray();
print(`Orders still requiring manual review: ${manualReview.length}`);
if (manualReview.length) printjson(manualReview);
