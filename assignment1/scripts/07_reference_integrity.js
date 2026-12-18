const failures = [];
function audit(source, field, target, { optional = false, match = null, capture = false } = {}) {
  const query = match || (optional ? { [field]: { $ne: null } } : {});
  const pipeline = [
    { $match: query },
    { $lookup: { from: target, localField: field, foreignField: "_id", as: "linked" } },
    { $match: capture ? {
      $expr: { $ne: [{ $size: {
        $filter: { input: "$linked", as: "p", cond: {
          $and: [
            { $eq: [{ $type: "$$p.captured_at" }, "date"] },
            { $eq: ["$$p.order_id", "$order_id"] },
          ],
        } },
      } }, 1] },
    } : { "linked.0": { $exists: false } } },
    { $project: { _id: 1 } },
  ];
  const broken = db.getCollection(source).aggregate(pipeline).toArray();
  const checked = db.getCollection(source).countDocuments(query);
  print(`${source}.${field} -> ${target}: checked=${checked}, invalid=${broken.length}`);
  if (broken.length) {
    printjson(broken.slice(0, 5));
    failures.push(`${source}.${field}`);
  }
}

print(`Reference integrity audit for ${db.getName()}`);
audit("orders", "customer_id", "customers");
audit("inventory_movements", "batch_id", "inventory_batches");
audit("payments", "order_id", "orders");
audit("deliveries", "order_id", "orders");
audit("returns_refunds", "order_id", "orders");
audit("returns_refunds", "payment_id", "payments", {
  capture: true,
  match: { $or: [{ payment_id: { $ne: null } }, { refund_status: "processed", refund_amount_paise: { $gt: 0 } }] },
});
audit("returns_refunds", "restock_batch_id", "inventory_batches", { optional: true });
if (failures.length) throw new Error(`Reference failures: ${failures.join(", ")}`);
print("PASS: all audited references resolve.");
