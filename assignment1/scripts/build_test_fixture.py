#!/usr/bin/env python3
"""
Dark Batch - test fixture builder.

Builds a SEPARATE, SEPARATELY-LABELLED miniature dataset under
data/test_fixture/ containing a small set of valid baseline documents plus
11 deliberately malformed records, one for each data-quality rule the
assignment asks us to check for. This fixture is never mixed into the real
dataset or loaded into the dark_batch / dark_batch_staging databases - it
is loaded only into dark_batch_test_fixture, purely to demonstrate that the
quality-check script (04_data_quality_checks.js) actually catches each kind
of problem it claims to check for.

Run: python3 scripts/build_test_fixture.py
"""
import datetime as dt
import json
import os

from bson import json_util

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "test_fixture")
UTC = dt.timezone.utc


def d(y, m, day, h=0, mi=0):
    return dt.datetime(y, m, day, h, mi, tzinfo=UTC)


# ---------------------------------------------------------------------
# Valid baseline documents (context for the broken ones to reference)
# ---------------------------------------------------------------------

customers = [
    {"_id": "FXCUST01", "name": "Test Customer One", "phone": "+91-9000000001",
     "email": "fx.customer1@example-mail.com", "registered_at": d(2026, 1, 1), "status": "active",
     "addresses": [{"address_id": "ADDR1", "label": "home", "line1": "Test Lane 1",
                    "locality": "Test Locality", "city": "Delhi", "pincode": "110001",
                    "lat": 28.63, "lng": 77.21, "is_default": True}]},
]

products = [
    {"_id": "FXSKU01", "name": "Test Milk 500 ml", "category": "Dairy", "pack_size": "500 ml",
     "unit_price_paise": 2800, "shelf_life_days": 7, "storage_class": "chilled",
     "is_active": True, "created_at": d(2025, 12, 15)},
]

dark_stores = [
    {"_id": "FXDS01", "name": "Test Dark Store", "city": "Delhi", "locality": "Test Locality",
     "lat": 28.63, "lng": 77.21, "delivery_radius_km": 3.5,
     "operating_hours": {"open": "07:00", "close": "23:00", "timezone": "Asia/Kolkata"},
     "is_active": True},
    {"_id": "FXDS02", "name": "Other Test Dark Store", "city": "Gurugram", "locality": "Other Locality",
     "lat": 28.49, "lng": 77.08, "delivery_radius_km": 4.0,
     "operating_hours": {"open": "07:00", "close": "23:00", "timezone": "Asia/Kolkata"},
     "is_active": True},
]

suppliers = [
    {"_id": "FXSUP01", "name": "Test Dairy Supplier", "category_focus": ["Dairy"],
     "contact_phone": "+91-11-40000000", "lead_time_days": 1, "is_active": True},
]

purchase_orders = [
    {"_id": "FXPO001", "supplier_id": "FXSUP01", "store_id": "FXDS01", "status": "received",
     "placed_at": d(2026, 1, 1, 5), "expected_delivery_at": d(2026, 1, 1, 6),
     "created_from_reorder": False,
     "lines": [{"product_id": "FXSKU01", "ordered_qty": 20, "received_qty": 20, "unit_cost_paise": 1680}]},
]

# A VALID batch, used as a correct reference point / control.
# po_line_index=10 is deliberately distinct from the duplicate pair below
# (which uses po_line_index=0), so the duplicate-IDs check counts exactly
# that one seeded duplicate and nothing else.
inventory_batches_valid = [
    {"_id": "FXB001", "product_id": "FXSKU01", "store_id": "FXDS01", "supplier_id": "FXSUP01",
     "purchase_order_id": "FXPO001", "po_line_index": 10, "received_qty": 20,
     "current_units": 18, "reserved_units": 0, "unit_cost_paise": 1680,
     "received_at": d(2026, 1, 1, 6), "expiry_at": d(2026, 1, 8, 6), "status": "active"},
]

inventory_movements_valid = [
    {"_id": "FXMOV001", "batch_id": "FXB001", "product_id": "FXSKU01", "store_id": "FXDS01",
     "movement_type": "receipt", "qty_delta": 20, "event_time": d(2026, 1, 1, 6),
     "source_ref": {"type": "purchase_order", "id": "FXPO001"}, "resulting_balance": 20, "reason": None},
    {"_id": "FXMOV002", "batch_id": "FXB001", "product_id": "FXSKU01", "store_id": "FXDS01",
     "movement_type": "dispatch", "qty_delta": -2, "event_time": d(2026, 1, 1, 9),
     "source_ref": {"type": "order", "id": "FXO001"}, "resulting_balance": 18, "reason": None},
]

orders_valid = [
    {"_id": "FXO001", "customer_id": "FXCUST01", "store_id": "FXDS01", "address_id": "ADDR1",
     "placed_at": d(2026, 1, 1, 9), "status": "delivered",
     "status_history": [{"status": "placed", "at": d(2026, 1, 1, 9), "note": None},
                         {"status": "delivered", "at": d(2026, 1, 1, 10), "note": None}],
     "items": [{"product_id": "FXSKU01", "qty": 2, "unit_price_paise": 2800, "line_total_paise": 5600,
                "allocations": [{"batch_id": "FXB001", "qty": 2}]}],
     "order_total_paise": 5600, "cancellation": None, "rider_id": None},
]

payments_valid = [
    {"_id": "FXPAY001", "order_id": "FXO001", "amount_paise": 5600, "method": "UPI",
     "status": "captured", "attempted_at": d(2026, 1, 1, 9), "captured_at": d(2026, 1, 1, 9, 1),
     "failure_reason": None},
]

# ---------------------------------------------------------------------
# Deliberately malformed documents - ONE PER DATA-QUALITY RULE
# ---------------------------------------------------------------------

# Rule 1: duplicate IDs -> two inventory_batches receiving the SAME purchase
# order line twice (duplicate (purchase_order_id, po_line_index)).
bad_duplicate_batches = [
    {"_id": "FXB901", "product_id": "FXSKU01", "store_id": "FXDS01", "supplier_id": "FXSUP01",
     "purchase_order_id": "FXPO001", "po_line_index": 0, "received_qty": 20,
     "current_units": 20, "reserved_units": 0, "unit_cost_paise": 1680,
     "received_at": d(2026, 1, 1, 6), "expiry_at": d(2026, 1, 8, 6), "status": "active"},
    {"_id": "FXB902", "product_id": "FXSKU01", "store_id": "FXDS01", "supplier_id": "FXSUP01",
     "purchase_order_id": "FXPO001", "po_line_index": 0,  # <-- duplicate of FXB901's PO line
     "received_qty": 20, "current_units": 20, "reserved_units": 0, "unit_cost_paise": 1680,
     "received_at": d(2026, 1, 1, 6), "expiry_at": d(2026, 1, 8, 6), "status": "active"},
]
# Each gets its own matching receipt movement so this pair's only seeded
# problem is the duplicate PO-line receipt (rule 1), not an unreconciled
# ledger (rule 10).
bad_duplicate_movements = [
    {"_id": "FXMOV908", "batch_id": "FXB901", "product_id": "FXSKU01", "store_id": "FXDS01",
     "movement_type": "receipt", "qty_delta": 20, "event_time": d(2026, 1, 1, 6),
     "source_ref": {"type": "purchase_order", "id": "FXPO001"}, "resulting_balance": 20, "reason": None},
    {"_id": "FXMOV909", "batch_id": "FXB902", "product_id": "FXSKU01", "store_id": "FXDS01",
     "movement_type": "receipt", "qty_delta": 20, "event_time": d(2026, 1, 1, 6),
     "source_ref": {"type": "purchase_order", "id": "FXPO001"}, "resulting_balance": 20, "reason": None},
]

# Rule 2: nulls in a required field -> customer with name = null.
bad_null_customer = [
    {"_id": "FXCUST902", "name": None, "phone": "+91-9000000099",
     "email": "fx.badnull@example-mail.com", "registered_at": d(2026, 1, 1), "status": "active",
     "addresses": [{"address_id": "ADDR1", "label": "home", "line1": "Test Lane 9",
                    "locality": "Test Locality", "city": "Delhi", "pincode": "110001",
                    "lat": 28.63, "lng": 77.21, "is_default": True}]},
]

# Rule 3: type mismatch -> unit_price_paise stored as a string, not an int.
bad_type_product = [
    {"_id": "FXSKU902", "name": "Bad Type Product", "category": "Dairy", "pack_size": "1 L",
     "unit_price_paise": "4200", "shelf_life_days": 7, "storage_class": "chilled",
     "is_active": True, "created_at": d(2025, 12, 15)},
]

# Rule 4: inconsistent / invalid category -> category outside the allowed set.
bad_category_product = [
    {"_id": "FXSKU903", "name": "Bad Category Product", "category": "Furniture", "pack_size": "1 pc",
     "unit_price_paise": 500000, "shelf_life_days": 3650, "storage_class": "ambient",
     "is_active": True, "created_at": d(2025, 12, 15)},
]

# Rule 5: invalid ranges/dates -> expiry_at BEFORE received_at, and negative current_units.
bad_dates_batch = [
    {"_id": "FXB903", "product_id": "FXSKU01", "store_id": "FXDS01", "supplier_id": "FXSUP01",
     "purchase_order_id": "FXPO001", "po_line_index": 1, "received_qty": 10,
     "current_units": -3, "reserved_units": 0, "unit_cost_paise": 1680,
     "received_at": d(2026, 1, 10, 6), "expiry_at": d(2026, 1, 5, 6),  # expiry before receipt!
     "status": "active"},
]

# Rule 6: broken references -> order referencing a customer_id that does not exist.
bad_reference_order = [
    {"_id": "FXO902", "customer_id": "FXCUST_DOES_NOT_EXIST", "store_id": "FXDS01",
     "address_id": "ADDR1", "placed_at": d(2026, 1, 2, 9), "status": "delivered",
     "status_history": [{"status": "placed", "at": d(2026, 1, 2, 9), "note": None},
                         {"status": "delivered", "at": d(2026, 1, 2, 10), "note": None}],
     "items": [{"product_id": "FXSKU01", "qty": 1, "unit_price_paise": 2800, "line_total_paise": 2800,
                "allocations": [{"batch_id": "FXB001", "qty": 1}]}],
     "order_total_paise": 2800, "cancellation": None, "rider_id": None},
]

# Rule 7: mismatched store/SKU allocation -> order at FXDS01 allocates from a
# batch that physically belongs to FXDS02 (a different store).
# Given a matching receipt movement so it reconciles cleanly on its own -
# this batch's only seeded problem is the store mismatch (rule 7), not an
# unreconciled ledger (rule 10).
bad_store_mismatch_batch = [
    {"_id": "FXB904", "product_id": "FXSKU01", "store_id": "FXDS02", "supplier_id": "FXSUP01",
     "purchase_order_id": "FXPO001", "po_line_index": 2, "received_qty": 15,
     "current_units": 15, "reserved_units": 0, "unit_cost_paise": 1680,
     "received_at": d(2026, 1, 1, 6), "expiry_at": d(2026, 1, 8, 6), "status": "active"},
]
bad_store_mismatch_movement = [
    {"_id": "FXMOV905", "batch_id": "FXB904", "product_id": "FXSKU01", "store_id": "FXDS02",
     "movement_type": "receipt", "qty_delta": 15, "event_time": d(2026, 1, 1, 6),
     "source_ref": {"type": "purchase_order", "id": "FXPO001"}, "resulting_balance": 15, "reason": None},
]
bad_store_mismatch_order = [
    {"_id": "FXO903", "customer_id": "FXCUST01", "store_id": "FXDS01",  # order is at DS01...
     "address_id": "ADDR1", "placed_at": d(2026, 1, 2, 9), "status": "delivered",
     "status_history": [{"status": "placed", "at": d(2026, 1, 2, 9), "note": None},
                         {"status": "delivered", "at": d(2026, 1, 2, 10), "note": None}],
     "items": [{"product_id": "FXSKU01", "qty": 1, "unit_price_paise": 2800, "line_total_paise": 2800,
                "allocations": [{"batch_id": "FXB904", "qty": 1}]}],  # ...but allocates from DS02's batch
     "order_total_paise": 2800, "cancellation": None, "rider_id": None},
]

# Rule 8: expired allocation -> order allocates from a batch whose expiry_at
# is BEFORE the order's placed_at (sold from stock that had already expired).
# received_qty/current_units match (9 = 9, matching receipt movement below)
# so this batch's only seeded problem is the expired allocation (rule 8).
bad_expired_batch = [
    {"_id": "FXB905", "product_id": "FXSKU01", "store_id": "FXDS01", "supplier_id": "FXSUP01",
     "purchase_order_id": "FXPO001", "po_line_index": 3, "received_qty": 9,
     "current_units": 9, "reserved_units": 0, "unit_cost_paise": 1680,
     "received_at": d(2025, 12, 1, 6), "expiry_at": d(2025, 12, 8, 6),  # expired well before Jan 2026
     "status": "expired"},
]
bad_expired_movement = [
    {"_id": "FXMOV906", "batch_id": "FXB905", "product_id": "FXSKU01", "store_id": "FXDS01",
     "movement_type": "receipt", "qty_delta": 9, "event_time": d(2025, 12, 1, 6),
     "source_ref": {"type": "purchase_order", "id": "FXPO001"}, "resulting_balance": 9, "reason": None},
]
bad_expired_order = [
    {"_id": "FXO904", "customer_id": "FXCUST01", "store_id": "FXDS01", "address_id": "ADDR1",
     "placed_at": d(2026, 1, 3, 9),  # placed long AFTER the batch above expired
     "status": "delivered",
     "status_history": [{"status": "placed", "at": d(2026, 1, 3, 9), "note": None},
                         {"status": "delivered", "at": d(2026, 1, 3, 10), "note": None}],
     "items": [{"product_id": "FXSKU01", "qty": 1, "unit_price_paise": 2800, "line_total_paise": 2800,
                "allocations": [{"batch_id": "FXB905", "qty": 1}]}],
     "order_total_paise": 2800, "cancellation": None, "rider_id": None},
]

# Rule 9: negative available stock -> reserved_units > current_units.
# received_qty/current_units match (5 = 5, matching receipt movement below)
# so this batch's only seeded problem is the reservation overrun (rule 9).
bad_negative_available_batch = [
    {"_id": "FXB906", "product_id": "FXSKU01", "store_id": "FXDS01", "supplier_id": "FXSUP01",
     "purchase_order_id": "FXPO001", "po_line_index": 4, "received_qty": 5,
     "current_units": 5, "reserved_units": 8,  # reserved MORE than on-hand -> negative available
     "unit_cost_paise": 1680, "received_at": d(2026, 1, 1, 6), "expiry_at": d(2026, 1, 8, 6),
     "status": "active"},
]
bad_negative_available_movement = [
    {"_id": "FXMOV907", "batch_id": "FXB906", "product_id": "FXSKU01", "store_id": "FXDS01",
     "movement_type": "receipt", "qty_delta": 5, "event_time": d(2026, 1, 1, 6),
     "source_ref": {"type": "purchase_order", "id": "FXPO001"}, "resulting_balance": 5, "reason": None},
]

# Rule 10: unreconciled stock total -> batch's current_units does NOT equal
# the sum of its own inventory_movements (ledger doesn't add up).
bad_unreconciled_batch = [
    {"_id": "FXB907", "product_id": "FXSKU01", "store_id": "FXDS01", "supplier_id": "FXSUP01",
     "purchase_order_id": "FXPO001", "po_line_index": 5, "received_qty": 20,
     "current_units": 15,  # should be 20 - 2 = 18 per its own movements below, but says 15
     "reserved_units": 0, "unit_cost_paise": 1680,
     "received_at": d(2026, 1, 1, 6), "expiry_at": d(2026, 1, 8, 6), "status": "active"},
]
bad_unreconciled_movements = [
    {"_id": "FXMOV903", "batch_id": "FXB907", "product_id": "FXSKU01", "store_id": "FXDS01",
     "movement_type": "receipt", "qty_delta": 20, "event_time": d(2026, 1, 1, 6),
     "source_ref": {"type": "purchase_order", "id": "FXPO001"}, "resulting_balance": 20, "reason": None},
    {"_id": "FXMOV904", "batch_id": "FXB907", "product_id": "FXSKU01", "store_id": "FXDS01",
     "movement_type": "dispatch", "qty_delta": -2, "event_time": d(2026, 1, 1, 9),
     "source_ref": {"type": "order", "id": "FXO001"}, "resulting_balance": 18, "reason": None},
]

# Rule 11: unreconciled payment/refund total -> refund amount exceeds the
# linked payment's captured amount.
bad_overrefund = [
    {"_id": "FXRET901", "order_id": "FXO001", "payment_id": "FXPAY001",
     "type": "refund", "reason": "fixture: over-refund test",
     "requested_at": d(2026, 1, 2, 9), "items": None,
     "refund_amount_paise": 4000,  # combined with the next refund, exceeds 5600 paise
     "refund_status": "processed", "processed_at": d(2026, 1, 2, 10), "restock_batch_id": None},
    {"_id": "FXRET902", "order_id": "FXO001", "payment_id": "FXPAY001",
     "type": "refund", "reason": "fixture: cumulative over-refund test",
     "requested_at": d(2026, 1, 2, 10), "items": None,
     "refund_amount_paise": 4000,
     "refund_status": "processed", "processed_at": d(2026, 1, 2, 11), "restock_batch_id": None},
]

inventory_batches = (inventory_batches_valid + bad_duplicate_batches + bad_dates_batch
                     + bad_store_mismatch_batch + bad_expired_batch
                     + bad_negative_available_batch + bad_unreconciled_batch)
inventory_movements = (inventory_movements_valid + bad_duplicate_movements
                       + bad_store_mismatch_movement + bad_expired_movement
                       + bad_negative_available_movement + bad_unreconciled_movements)
# Note: FXB903 (invalid_ranges_and_dates: negative current_units, expiry
# before receipt) deliberately has NO movements at all, so besides tripping
# the invalid-ranges check it also legitimately trips the unreconciled-stock
# check (sum of its movements, zero, does not equal its stated -3 units).
# This overlap is intentional and realistic: a single corrupt record can
# fail more than one quality rule at once.
orders = orders_valid + bad_reference_order + bad_store_mismatch_order + bad_expired_order
payments = payments_valid
returns_refunds = bad_overrefund
customers = customers + bad_null_customer
products = products + bad_type_product + bad_category_product

collections = {
    "customers": customers,
    "products": products,
    "dark_stores": dark_stores,
    "suppliers": suppliers,
    "purchase_orders": purchase_orders,
    "inventory_batches": inventory_batches,
    "inventory_movements": inventory_movements,
    "orders": orders,
    "payments": payments,
    "returns_refunds": returns_refunds,
}


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    manifest = {}
    for name, docs in collections.items():
        path = os.path.join(OUT_DIR, f"{name}.json")
        with open(path, "w") as f:
            f.write(json_util.dumps(docs, indent=2, json_options=json_util.RELAXED_JSON_OPTIONS))
        manifest[name] = len(docs)

    manifest_doc = {
        "label": "SEPARATELY LABELLED TEST FIXTURE - deliberately malformed records. "
                 "NOT part of the real Dark Batch dataset. Used only to demonstrate that "
                 "scripts/04_data_quality_checks.js catches each seeded problem.",
        "seeded_issues": [
            "1. duplicate_ids: FXB901/FXB902 both claim purchase_order_id=FXPO001, po_line_index=0",
            "2. nulls: FXCUST902.name is null",
            "3. type_mismatch: FXSKU902.unit_price_paise is a string, not an int",
            "4. inconsistent_categories: FXSKU903.category = 'Furniture' (not an allowed category)",
            "5. invalid_ranges_dates: FXB903.expiry_at is before its received_at; current_units is negative",
            "6. broken_references: FXO902.customer_id does not exist in customers",
            "7. mismatched_store_sku_allocations: FXO903 (store FXDS01) allocates from FXB904 (store FXDS02)",
            "8. expired_allocations: FXO904 allocates from FXB905, which expired before the order was placed",
            "9. negative_available_stock: FXB906 has reserved_units (8) > current_units (5)",
            "10. unreconciled_stock_totals: FXB907.current_units (15) != sum of its own movements (18)",
            "11. unreconciled_payment_totals: FXRET901 and FXRET902 total 8000 paise against 5600 captured",
            "NOTE: FXB903 (rule 5) also trips rule 9 and rule 10, not just rule 10: its negative "
            "current_units makes available stock (current_units - reserved_units) negative even with "
            "reserved_units=0, and having no movements at all against a non-zero stated balance is "
            "inherently unreconciled too. This three-way overlap on one corrupt record is intentional "
            "and realistic, not a bug - the quality-check totals above (13 raw hits across all rules, "
            "11 distinct seeded issues once overlaps are counted once) reflect this correctly.",
        ],
        "row_counts": manifest,
    }
    with open(os.path.join(OUT_DIR, "_fixture_manifest.json"), "w") as f:
        json.dump(manifest_doc, f, indent=2)
    print(json.dumps(manifest_doc, indent=2))


if __name__ == "__main__":
    main()
