// Dark Batch - Step 6: the advanced demonstration - full batch trace and
// stock reconciliation for the brief's worked example:
//   "A store receives 20 units of milk into batch B001. Order O001 buys two
//    units allocated from B001. The ledger shows +20 on receipt and -2 on
//    dispatch, leaving 18."
//
// Run: mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts/06_batch_trace.js
//
// The trace returns: the batch itself, its supplier, its purchase order,
// every stock movement against it, the order line(s) that drew from it, and
// the final reconciled remaining stock.

const BATCH_ID = "B001";

print(`================ Batch trace: ${BATCH_ID} ================\n`);

// ---- 1. the batch itself ----
const batch = db.inventory_batches.findOne({ _id: BATCH_ID });
print("1. Batch document:");
printjson(batch);

// ---- 2. its supplier ----
const supplier = db.suppliers.findOne({ _id: batch.supplier_id });
print("\n2. Supplier that provided this batch:");
printjson(supplier);

// ---- 3. its purchase order ----
const po = db.purchase_orders.findOne({ _id: batch.purchase_order_id });
print("\n3. Purchase order this batch was received against:");
printjson(po);

// ---- 4. every stock movement against this batch (the ledger) ----
const movements = db.inventory_movements.find({ batch_id: BATCH_ID }).sort({ event_time: 1 }).toArray();
print("\n4. Stock movements (the ledger), in chronological order:");
printjson(movements);

const ledgerSum = movements.reduce((a, m) => a + m.qty_delta, 0);
print(`\n   Ledger sum of qty_delta = ${ledgerSum}`);
print(`   Batch's stored current_units = ${batch.current_units}`);
print(`   Reconciled? ${ledgerSum === batch.current_units ? "YES - ledger sum matches stored balance" : "NO - MISMATCH"}`);

// ---- 5. the order line(s) that drew from this batch ----
const ordersUsingBatch = db.orders.aggregate([
  { $unwind: "$items" },
  { $unwind: "$items.allocations" },
  { $match: { "items.allocations.batch_id": BATCH_ID } },
  { $project: {
      _id: 0, order_id: "$_id", store_id: 1, status: 1, placed_at: 1,
      product_id: "$items.product_id", qty_from_this_batch: "$items.allocations.qty",
      unit_price_paise: "$items.unit_price_paise",
  } },
]).toArray();
print("\n5. Order line(s) allocated from this batch:");
printjson(ordersUsingBatch);

// ---- 6. summary matching the brief's worked example ----
const receiptTotal = movements.filter(m => m.movement_type === "receipt").reduce((a, m) => a + m.qty_delta, 0);
const dispatchTotal = -movements.filter(m => m.movement_type === "dispatch").reduce((a, m) => a + m.qty_delta, 0);

print("\n================ Summary ================");
print(`Product: ${batch.product_id}  |  Store: ${batch.store_id}  |  Batch: ${batch._id}`);
print(`Received: +${receiptTotal} units`);
print(`Dispatched: -${dispatchTotal} units`);
print(`Remaining stock (current_units): ${batch.current_units}`);
print(`Expected per the brief: +20 receipt, -2 dispatch, 18 remaining -> ` +
      `${receiptTotal === 20 && dispatchTotal === 2 && batch.current_units === 18 ? "MATCH" : "DOES NOT MATCH"}`);
