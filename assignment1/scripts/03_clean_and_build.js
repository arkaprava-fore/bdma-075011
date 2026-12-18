// Dark Batch - Step 3: build the clean, analysis-ready database from staging.
// Run: mongosh scripts/03_clean_and_build.js
//
// Reads from dark_batch_staging (left untouched) and writes into dark_batch
// (dropped and rebuilt every run, so reruns are safe/predictable). Applies:
//   1. light normalization (trim string fields),
//   2. $jsonSchema validators per collection,
//   3. indexes needed by the required queries.
// Logs before/after counts so this doubles as part of the quality-log
// evidence trail.

const STAGING_DB = "dark_batch_staging";
const CLEAN_DB = "dark_batch";

const stagingDb = db.getSiblingDB(STAGING_DB);
const cleanDb = db.getSiblingDB(CLEAN_DB);

print(`Dropping existing database '${CLEAN_DB}' (if any) for a predictable rerun...`);
cleanDb.dropDatabase();

function trimStrings(doc) {
  const out = {};
  for (const [k, v] of Object.entries(doc)) {
    if (typeof v === "string") out[k] = v.trim();
    else out[k] = v;
  }
  return out;
}

const CATEGORY_ENUM = ["Dairy", "Fruits & Vegetables", "Snacks", "Beverages",
  "Personal Care", "Household", "Bakery", "Frozen", "Staples"];
const STORAGE_ENUM = ["ambient", "chilled", "frozen"];
const ORDER_STATUS_ENUM = ["placed", "confirmed", "picking", "packed", "dispatched",
  "delivered", "cancelled", "failed"];

const schemas = {
  customers: {
    bsonType: "object",
    required: ["_id", "name", "phone", "email", "status", "addresses"],
    properties: {
      name: { bsonType: "string" },
      status: { enum: ["active", "inactive"] },
      addresses: { bsonType: "array", minItems: 1 },
    },
  },
  products: {
    bsonType: "object",
    required: ["_id", "name", "category", "unit_price_paise", "shelf_life_days", "storage_class"],
    properties: {
      category: { enum: CATEGORY_ENUM },
      storage_class: { enum: STORAGE_ENUM },
      unit_price_paise: { bsonType: ["int", "long"], minimum: 1 },
      shelf_life_days: { bsonType: ["int", "long"], minimum: 1 },
    },
  },
  dark_stores: {
    bsonType: "object",
    required: ["_id", "name", "city", "operating_hours"],
  },
  suppliers: {
    bsonType: "object",
    required: ["_id", "name", "category_focus", "lead_time_days"],
    properties: { lead_time_days: { bsonType: ["int", "long"], minimum: 0 } },
  },
  riders: {
    bsonType: "object",
    required: ["_id", "name", "assigned_store_id", "status"],
    properties: { status: { enum: ["active", "on_leave", "inactive"] } },
  },
  purchase_orders: {
    bsonType: "object",
    required: ["_id", "supplier_id", "store_id", "status", "lines"],
    properties: {
      status: { enum: ["open", "partially_received", "received", "cancelled"] },
      lines: { bsonType: "array", minItems: 1 },
    },
  },
  inventory_batches: {
    bsonType: "object",
    required: ["_id", "product_id", "store_id", "received_qty", "current_units",
      "reserved_units", "received_at", "expiry_at", "status"],
    properties: {
      current_units: { bsonType: ["int", "long"], minimum: 0 },
      reserved_units: { bsonType: ["int", "long"], minimum: 0 },
      received_qty: { bsonType: ["int", "long"], minimum: 1 },
      status: { enum: ["active", "expired", "exhausted"] },
    },
  },
  inventory_movements: {
    bsonType: "object",
    required: ["_id", "batch_id", "movement_type", "qty_delta", "event_time"],
    properties: {
      movement_type: { enum: ["receipt", "dispatch", "write_off", "return_restock"] },
      qty_delta: { bsonType: ["int", "long"] },
    },
  },
  orders: {
    bsonType: "object",
    required: ["_id", "customer_id", "store_id", "status", "items", "order_total_paise"],
    properties: {
      status: { enum: ORDER_STATUS_ENUM },
      items: { bsonType: "array", minItems: 1 },
      order_total_paise: { bsonType: ["int", "long"], minimum: 0 },
    },
  },
  payments: {
    bsonType: "object",
    required: ["_id", "order_id", "amount_paise", "method", "status"],
    properties: {
      status: { enum: ["initiated", "captured", "failed", "refunded", "partially_refunded"] },
      amount_paise: { bsonType: ["int", "long"], minimum: 0 },
    },
  },
  deliveries: {
    bsonType: "object",
    required: ["_id", "order_id", "rider_id", "status", "attempt_number"],
    properties: { status: { enum: ["dispatched", "delivered", "failed", "returned"] } },
  },
  returns_refunds: {
    bsonType: "object",
    required: ["_id", "order_id", "type", "refund_amount_paise", "refund_status"],
    properties: {
      type: { enum: ["return", "refund", "return_and_refund"] },
      refund_status: { enum: ["pending", "processed", "rejected"] },
      refund_amount_paise: { bsonType: ["int", "long"], minimum: 0 },
    },
  },
};

const indexSpecs = {
  customers: [{ key: { "addresses.city": 1 } }],
  products: [{ key: { category: 1 } }],
  dark_stores: [{ key: { city: 1 } }],
  purchase_orders: [{ key: { store_id: 1, status: 1 } }, { key: { supplier_id: 1 } }],
  inventory_batches: [
    { key: { store_id: 1, product_id: 1, expiry_at: 1 } },
    { key: { status: 1, expiry_at: 1 } },
    { key: { purchase_order_id: 1, po_line_index: 1 } },
  ],
  inventory_movements: [{ key: { batch_id: 1 } }, { key: { event_time: 1 } }],
  orders: [
    { key: { customer_id: 1 } },
    { key: { store_id: 1, status: 1 } },
    { key: { placed_at: 1 } },
    { key: { "items.allocations.batch_id": 1 } },
  ],
  payments: [{ key: { order_id: 1 } }, { key: { status: 1 } }],
  deliveries: [{ key: { order_id: 1 } }, { key: { rider_id: 1 } }],
  returns_refunds: [{ key: { order_id: 1 } }, { key: { payment_id: 1 } }],
};

const collections = [
  "customers", "products", "dark_stores", "suppliers", "riders",
  "purchase_orders", "inventory_batches", "inventory_movements",
  "orders", "payments", "deliveries", "returns_refunds",
];

const beforeAfter = [];

for (const name of collections) {
  const before = stagingDb.getCollection(name).countDocuments();
  const docs = stagingDb.getCollection(name).find().toArray().map(trimStrings);

  const validatorOpt = schemas[name] ? { validator: { $jsonSchema: schemas[name] }, validationLevel: "strict" } : {};
  cleanDb.createCollection(name, validatorOpt);

  let inserted = 0, rejected = 0;
  if (docs.length > 0) {
    try {
      const res = cleanDb.getCollection(name).insertMany(docs, { ordered: false });
      inserted = Object.keys(res.insertedIds).length;
    } catch (e) {
      // With ordered:false, successful inserts still happened; count what made it in.
      inserted = cleanDb.getCollection(name).countDocuments();
      rejected = docs.length - inserted;
    }
  }
  const after = cleanDb.getCollection(name).countDocuments();

  for (const spec of (indexSpecs[name] || [])) {
    cleanDb.getCollection(name).createIndex(spec.key);
  }

  beforeAfter.push({ collection: name, before_count: before, after_count: after, rejected_by_validator: rejected });
  print(`${name}: staging=${before} -> clean=${after} (rejected=${rejected})`);
}

print("\n=== Clean build summary (before/after) ===");
printjson(beforeAfter);
