#!/usr/bin/env python3
"""
Dark Batch - synthetic data generator.

Simulates a fictional quick-commerce (dark store) operator in Delhi NCR,
Jan-Jun 2026, and emits one MongoDB-compatible Extended JSON file per
collection under data/raw/, plus data/raw/generation_settings.json
recording the seed, config and row counts.

All data is synthetic / fictional. Deterministic given the same --seed.
Run: python3 scripts/generate_data.py
"""

import argparse
import datetime as dt
import json
import os
import random

from bson import json_util

# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------

DEFAULT_SEED = 42
START_DATE = dt.date(2026, 1, 1)
END_DATE = dt.date(2026, 6, 30)
ORDER_TARGET = 1000
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

# The brief's worked demonstration trace uses product "milk", store receiving
# 20 units into batch B001, order O001 buying 2 units from it, leaving 18.
# We guarantee this exactly by making the first product/store/order in
# creation order be this fixed case (see build_products/build_stores and
# the special-cased first order below). This is documented, not hidden.
DEMO_PRODUCT_ID = "SKU0001"
DEMO_STORE_ID = "DS001"
DEMO_CUSTOMER_ID = "CUST0001"
DEMO_RECEIVED_QTY = 20
DEMO_ORDER_QTY = 2

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")


def to_utc(ist_dt: dt.datetime) -> dt.datetime:
    """Convert an IST-aware datetime to UTC."""
    return ist_dt.astimezone(dt.timezone.utc)


def ist_datetime(d: dt.date, hour: int, minute: int = 0) -> dt.datetime:
    return dt.datetime(d.year, d.month, d.day, hour, minute, tzinfo=IST)


# --------------------------------------------------------------------------
# ID counters
# --------------------------------------------------------------------------

class Counter:
    def __init__(self, prefix, width):
        self.prefix = prefix
        self.width = width
        self.n = 0

    def next(self):
        self.n += 1
        return f"{self.prefix}{self.n:0{self.width}d}"


# --------------------------------------------------------------------------
# Master data builders
# --------------------------------------------------------------------------

CATEGORIES = [
    "Dairy", "Fruits & Vegetables", "Snacks", "Beverages",
    "Personal Care", "Household", "Bakery", "Frozen", "Staples",
]

STORAGE_BY_CATEGORY = {
    "Dairy": "chilled", "Fruits & Vegetables": "chilled", "Frozen": "frozen",
    "Bakery": "ambient", "Snacks": "ambient", "Beverages": "ambient",
    "Personal Care": "ambient", "Household": "ambient", "Staples": "ambient",
}

SHELF_LIFE_BY_CATEGORY = {
    "Dairy": 7, "Fruits & Vegetables": 5, "Frozen": 120, "Bakery": 3,
    "Snacks": 180, "Beverages": 270, "Personal Care": 540,
    "Household": 720, "Staples": 365,
}

PRODUCT_CATALOG = [
    # (name, category, pack_size, unit_price_paise, popularity_weight)
    ("Toned Milk 500 ml", "Dairy", "500 ml", 2800, 10),       # SKU0001 - demo product
    ("Curd Cup 400 g", "Dairy", "400 g", 4500, 8),
    ("Paneer 200 g", "Dairy", "200 g", 8900, 6),
    ("Butter 100 g", "Dairy", "100 g", 5500, 5),
    ("Cheese Slices 200 g", "Dairy", "200 g", 12000, 5),
    ("Banana 6pc", "Fruits & Vegetables", "6 pc", 4000, 7),
    ("Tomato 1 kg", "Fruits & Vegetables", "1 kg", 3500, 7),
    ("Onion 1 kg", "Fruits & Vegetables", "1 kg", 3200, 7),
    ("Potato 1 kg", "Fruits & Vegetables", "1 kg", 3000, 6),
    ("Spinach Bunch", "Fruits & Vegetables", "1 bunch", 2500, 4),
    ("Potato Chips 52 g", "Snacks", "52 g", 2000, 9),
    ("Namkeen Mix 200 g", "Snacks", "200 g", 5000, 6),
    ("Biscuits Pack", "Snacks", "150 g", 3000, 8),
    ("Chocolate Bar", "Snacks", "40 g", 4000, 7),
    ("Instant Noodles 4pk", "Snacks", "280 g", 5600, 8),
    ("Cola 750 ml", "Beverages", "750 ml", 4500, 8),
    ("Orange Juice 1 L", "Beverages", "1 L", 11000, 5),
    ("Packaged Water 1 L", "Beverages", "1 L", 2000, 9),
    ("Energy Drink 250 ml", "Beverages", "250 ml", 11500, 4),
    ("Tea Bags 100pc", "Beverages", "250 g", 25000, 3),
    ("Shampoo 180 ml", "Personal Care", "180 ml", 19500, 4),
    ("Toothpaste 150 g", "Personal Care", "150 g", 9500, 5),
    ("Soap Bar", "Personal Care", "100 g", 4500, 6),
    ("Hand Wash 250 ml", "Personal Care", "250 ml", 12500, 3),
    ("Dish Wash Liquid 500 ml", "Household", "500 ml", 11000, 5),
    ("Detergent 1 kg", "Household", "1 kg", 15000, 4),
    ("Trash Bags 30pc", "Household", "30 pc", 8000, 3),
    ("Tissue Box", "Household", "100 pull", 6500, 4),
    ("Bread 400 g", "Bakery", "400 g", 4500, 8),
    ("Bun Pack 6pc", "Bakery", "6 pc", 3500, 5),
    ("Frozen Peas 500 g", "Frozen", "500 g", 6500, 4),
    ("Frozen Paratha 5pc", "Frozen", "600 g", 9000, 5),
    ("Ice Cream Tub 500 ml", "Frozen", "500 ml", 15000, 5),
    ("Basmati Rice 1 kg", "Staples", "1 kg", 12000, 6),
    ("Atta 5 kg", "Staples", "5 kg", 28000, 5),
    ("Toor Dal 1 kg", "Staples", "1 kg", 15000, 5),
    ("Cooking Oil 1 L", "Staples", "1 L", 18000, 6),
]

STORE_CATALOG = [
    # (name, city, locality, lat, lng, delivery_radius_km, open, close)
    ("Connaught Place Dark Store", "Delhi", "Connaught Place", 28.6315, 77.2167, 3.5, "07:00", "23:00"),
    ("Cyber City Dark Store", "Gurugram", "DLF Cyber City", 28.4950, 77.0890, 4.0, "07:00", "23:30"),
    ("Sector 62 Dark Store", "Noida", "Sector 62", 28.6270, 77.3650, 4.0, "07:00", "23:00"),
    ("Raj Nagar Dark Store", "Ghaziabad", "Raj Nagar Extension", 28.6780, 77.4530, 4.5, "07:30", "22:30"),
    ("NIT Dark Store", "Faridabad", "NIT", 28.3670, 77.3100, 4.0, "07:30", "22:30"),
    ("Dwarka Dark Store", "Delhi", "Dwarka Sector 12", 28.5890, 77.0450, 3.5, "07:00", "23:00"),
]

SUPPLIER_CATALOG = [
    # (name, category_focus, lead_time_days)
    ("NCR Dairy Distributors", ["Dairy"], 1),
    ("Fresh Farm Produce Co.", ["Fruits & Vegetables"], 1),
    ("Metro Snacks & Beverages", ["Snacks", "Beverages"], 2),
    ("CarePlus FMCG Supply", ["Personal Care", "Household"], 3),
    ("Daily Bakehouse Supplies", ["Bakery"], 1),
    ("ColdChain Frozen Foods", ["Frozen"], 2),
    ("Staple Grains Wholesale", ["Staples"], 3),
]


def build_products():
    products = []
    counter = Counter("SKU", 4)
    for name, category, pack_size, price, pop in PRODUCT_CATALOG:
        pid = counter.next()
        products.append({
            "_id": pid,
            "name": name,
            "category": category,
            "pack_size": pack_size,
            "unit_price_paise": price,
            "shelf_life_days": SHELF_LIFE_BY_CATEGORY[category],
            "storage_class": STORAGE_BY_CATEGORY[category],
            "is_active": True,
            "created_at": dt.datetime(2025, 12, 15, tzinfo=dt.timezone.utc),
            "_popularity_weight": pop,  # internal only, stripped before export
        })
    assert products[0]["_id"] == DEMO_PRODUCT_ID
    return products


def build_stores():
    stores = []
    counter = Counter("DS", 3)
    for name, city, locality, lat, lng, radius, open_t, close_t in STORE_CATALOG:
        sid = counter.next()
        stores.append({
            "_id": sid,
            "name": name,
            "city": city,
            "locality": locality,
            "lat": lat,
            "lng": lng,
            "delivery_radius_km": radius,
            "operating_hours": {"open": open_t, "close": close_t, "timezone": "Asia/Kolkata"},
            "is_active": True,
        })
    assert stores[0]["_id"] == DEMO_STORE_ID
    return stores


def build_suppliers():
    suppliers = []
    counter = Counter("SUP", 3)
    for name, cats, lead in SUPPLIER_CATALOG:
        suppliers.append({
            "_id": counter.next(),
            "name": name,
            "category_focus": cats,
            "contact_phone": f"+91-11-4{random.randint(1000000, 9999999)}",
            "lead_time_days": lead,
            "is_active": True,
        })
    return suppliers


FIRST_NAMES = ["Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
               "Ananya", "Diya", "Saanvi", "Myra", "Aadhya", "Pari", "Ira", "Anika",
               "Rohan", "Karthik", "Nikhil", "Priya", "Sneha", "Pooja", "Rahul", "Simran",
               "Arnav", "Kabir", "Ishaan", "Riya", "Meera", "Tanvi"]
LAST_NAMES = ["Sharma", "Verma", "Gupta", "Singh", "Kumar", "Mehta", "Agarwal", "Chopra",
              "Malhotra", "Kapoor", "Joshi", "Nair", "Reddy", "Bhatia", "Saxena", "Rao",
              "Dey", "Sen", "Banerjee", "Mukherjee"]


def random_name(rng):
    return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"


def build_riders(stores, rng):
    riders = []
    counter = Counter("RID", 3)
    shifts = [("07:00", "15:00"), ("15:00", "23:00"), ("09:00", "21:00")]
    for store in stores:
        n_riders = rng.randint(4, 6)
        for _ in range(n_riders):
            start, end = rng.choice(shifts)
            riders.append({
                "_id": counter.next(),
                "name": random_name(rng),
                "phone": f"+91-9{rng.randint(100000000, 999999999)}",
                "assigned_store_id": store["_id"],
                "shift": {"start": start, "end": end},
                "status": "active",
                "joined_at": dt.datetime(2025, 12, 1, tzinfo=dt.timezone.utc),
            })
    return riders


def build_customers(stores, rng, n=350):
    customers = []
    counter = Counter("CUST", 4)
    customers_by_store = {s["_id"]: [] for s in stores}
    for i in range(n):
        cid = counter.next()
        # First customer is pinned to the demo store for the demo order.
        store = stores[0] if i == 0 else rng.choice(stores)
        jitter_lat = rng.uniform(-0.02, 0.02)
        jitter_lng = rng.uniform(-0.02, 0.02)
        addr_id = "ADDR1"
        customer = {
            "_id": cid,
            "name": random_name(rng),
            "phone": f"+91-9{rng.randint(100000000, 999999999)}",
            "email": f"user{i+1}@example-mail.com",
            "registered_at": dt.datetime(2025, 11, rng.randint(1, 28), tzinfo=dt.timezone.utc),
            "status": "active",
            "addresses": [{
                "address_id": addr_id,
                "label": "home",
                "line1": f"Flat {rng.randint(1, 400)}, Tower {rng.choice('ABCDEF')}",
                "locality": store["locality"],
                "city": store["city"],
                "pincode": f"{rng.randint(110000, 201310)}",
                "lat": store["lat"] + jitter_lat,
                "lng": store["lng"] + jitter_lng,
                "is_default": True,
            }],
            "_home_store_id": store["_id"],  # internal only
        }
        customers.append(customer)
        customers_by_store[store["_id"]].append(customer)
    assert customers[0]["_id"] == DEMO_CUSTOMER_ID
    return customers, customers_by_store


# --------------------------------------------------------------------------
# Simulation state
# --------------------------------------------------------------------------

class SimState:
    def __init__(self, products, stores, suppliers, riders, customers, customers_by_store, rng):
        self.products = products
        self.products_by_id = {p["_id"]: p for p in products}
        self.stores = stores
        self.suppliers = suppliers
        self.riders = riders
        self.riders_by_store = {}
        for r in riders:
            self.riders_by_store.setdefault(r["assigned_store_id"], []).append(r)
        self.customers = customers
        self.customers_by_store = customers_by_store
        self.rng = rng

        self.purchase_orders = []
        self.inventory_batches = []
        self.inventory_movements = []
        self.orders = []
        self.payments = []
        self.deliveries = []
        self.returns_refunds = []

        self.po_counter = Counter("PO", 5)
        self.batch_counter = Counter("B", 3)
        self.movement_counter = Counter("MOV", 7)
        self.order_counter = Counter("O", 4)
        self.payment_counter = Counter("PAY", 5)
        self.delivery_counter = Counter("DEL", 5)
        self.return_counter = Counter("RET", 5)

        # (store_id, product_id) -> list of batch dicts (excludes demo batch)
        self.batches_by_sp = {}
        # (store_id, product_id) -> po_id of currently open PO, or None
        self.open_po_by_sp = {}
        # (store_id, product_id) -> EWMA daily demand estimate
        self.demand_ewma = {}

        self.demo_batch_id = None

    def supplier_for(self, category):
        for s in self.suppliers:
            if category in s["category_focus"]:
                return s
        return self.suppliers[0]

    def record_movement(self, batch, movement_type, qty_delta, event_time, source_type, source_id, reason=None):
        batch["current_units"] += qty_delta
        mv = {
            "_id": self.movement_counter.next(),
            "batch_id": batch["_id"],
            "product_id": batch["product_id"],
            "store_id": batch["store_id"],
            "movement_type": movement_type,
            "qty_delta": qty_delta,
            "event_time": event_time,
            "source_ref": {"type": source_type, "id": source_id},
            "resulting_balance": batch["current_units"],
            "reason": reason,
        }
        self.inventory_movements.append(mv)
        return mv

    def create_batch(self, product_id, store_id, supplier_id, po_id, po_line_index,
                      qty, unit_cost, received_at, is_demo=False):
        product = self.products_by_id[product_id]
        batch = {
            "_id": self.batch_counter.next(),
            "product_id": product_id,
            "store_id": store_id,
            "supplier_id": supplier_id,
            "purchase_order_id": po_id,
            "po_line_index": po_line_index,
            "received_qty": qty,
            "current_units": 0,
            "reserved_units": 0,
            "unit_cost_paise": unit_cost,
            "received_at": received_at,
            "expiry_at": received_at + dt.timedelta(days=product["shelf_life_days"]),
            "status": "active",
        }
        self.inventory_batches.append(batch)
        self.record_movement(batch, "receipt", qty, received_at, "purchase_order", po_id)
        if is_demo:
            self.demo_batch_id = batch["_id"]
        else:
            self.batches_by_sp.setdefault((store_id, product_id), []).append(batch)
        return batch

    def create_purchase_order(self, store_id, product_id, qty, placed_at, created_from_reorder=True):
        product = self.products_by_id[product_id]
        supplier = self.supplier_for(product["category"])
        unit_cost = int(product["unit_price_paise"] * 0.6)  # cost ~60% of retail
        po = {
            "_id": self.po_counter.next(),
            "supplier_id": supplier["_id"],
            "store_id": store_id,
            "status": "open",
            "placed_at": placed_at,
            "expected_delivery_at": placed_at + dt.timedelta(days=supplier["lead_time_days"]),
            "created_from_reorder": created_from_reorder,
            "lines": [{
                "product_id": product_id,
                "ordered_qty": qty,
                "received_qty": 0,
                "unit_cost_paise": unit_cost,
            }],
        }
        self.purchase_orders.append(po)
        self.open_po_by_sp[(store_id, product_id)] = po["_id"]
        return po

    def receive_purchase_order(self, po):
        line = po["lines"][0]
        line["received_qty"] = line["ordered_qty"]
        po["status"] = "received"
        self.create_batch(
            product_id=line["product_id"], store_id=po["store_id"],
            supplier_id=po["supplier_id"], po_id=po["_id"], po_line_index=0,
            qty=line["ordered_qty"], unit_cost=line["unit_cost_paise"],
            received_at=po["expected_delivery_at"],
        )
        self.open_po_by_sp.pop((po["store_id"], line["product_id"]), None)

    def eligible_batches(self, store_id, product_id, at_time):
        batches = self.batches_by_sp.get((store_id, product_id), [])
        out = [b for b in batches
               if b["status"] == "active"
               and b["received_at"] <= at_time
               and b["expiry_at"] > at_time
               and (b["current_units"] - b["reserved_units"]) > 0]
        out.sort(key=lambda b: (b["expiry_at"], b["received_at"], b["_id"]))
        return out

    def try_allocate(self, store_id, product_id, qty, at_time):
        """FEFO allocation. Returns list of (batch, qty) or None if insufficient stock."""
        candidates = self.eligible_batches(store_id, product_id, at_time)
        remaining = qty
        plan = []
        for b in candidates:
            if remaining <= 0:
                break
            avail = b["current_units"] - b["reserved_units"]
            take = min(avail, remaining)
            if take > 0:
                plan.append((b, take))
                remaining -= take
        if remaining > 0:
            return None
        return plan


# --------------------------------------------------------------------------
# Demand model helpers
# --------------------------------------------------------------------------

HOUR_WEIGHTS = {  # IST hour -> relative order-volume weight
    7: 1, 8: 3, 9: 4, 10: 3, 11: 2, 12: 4, 13: 5, 14: 3, 15: 2, 16: 2,
    17: 3, 18: 5, 19: 6, 20: 6, 21: 4, 22: 2, 23: 1,
}

PAYMENT_METHOD_WEIGHTS = [("UPI", 55), ("card", 20), ("COD", 15), ("wallet", 10)]
PAYMENT_FAILURE_REASONS = ["insufficient balance", "bank declined", "gateway timeout"]
DELIVERY_FAILURE_REASONS = ["customer unavailable", "address not found", "rider incident", "weather delay"]
RETURN_REASONS = ["damaged item", "wrong item delivered", "quality issue", "missing item"]


def weighted_choice(rng, items_weights):
    items = [i for i, _ in items_weights]
    weights = [w for _, w in items_weights]
    return rng.choices(items, weights=weights, k=1)[0]


def pick_order_hour(rng):
    hours = list(HOUR_WEIGHTS.keys())
    weights = list(HOUR_WEIGHTS.values())
    return rng.choices(hours, weights=weights, k=1)[0]


def store_operating_window(store, day):
    oh = store["operating_hours"]
    oh_open = dt.datetime.strptime(oh["open"], "%H:%M").time()
    oh_close = dt.datetime.strptime(oh["close"], "%H:%M").time()
    return oh_open, oh_close


def within_hours(hour, open_t, close_t):
    return open_t.hour <= hour < close_t.hour


# --------------------------------------------------------------------------
# Order lifecycle simulation
# --------------------------------------------------------------------------

def simulate_order(state, store, placed_at_ist, forced_item=None, forced_customer=None, is_demo_order=False):
    """Build and progress one order through its full lifecycle. Mutates state in place."""
    store_id = store["_id"]
    rng = state.rng
    placed_at = to_utc(placed_at_ist)

    customers = state.customers_by_store.get(store_id) or state.customers
    customer = forced_customer or rng.choice(customers)

    # ---- choose items ----
    if forced_item is not None:
        chosen = [forced_item]
    else:
        n_items = rng.choices([1, 2, 3, 4], weights=[40, 30, 20, 10], k=1)[0]
        pool = [p for p in state.products if p["is_active"]]
        weights = [p["_popularity_weight"] for p in pool]
        chosen_products = []
        seen = set()
        attempts = 0
        while len(chosen_products) < n_items and attempts < 20:
            attempts += 1
            p = rng.choices(pool, weights=weights, k=1)[0]
            if p["_id"] not in seen:
                seen.add(p["_id"])
                chosen_products.append(p)
        chosen = [(p["_id"], rng.choices([1, 2, 3], weights=[60, 30, 10], k=1)[0]) for p in chosen_products]

    order_id = state.order_counter.next()
    items = []
    allocation_plans = {}
    stockout_product = None

    for product_id, qty in chosen:
        product = state.products_by_id[product_id]
        if is_demo_order and product_id == DEMO_PRODUCT_ID and store_id == DEMO_STORE_ID and state.demo_batch_id:
            plan = [(next(b for b in state.inventory_batches if b["_id"] == state.demo_batch_id), qty)]
        else:
            plan = state.try_allocate(store_id, product_id, qty, placed_at)
        # Always record the attempted line item (price is known regardless of
        # stock), even when it cannot be allocated - this keeps `items` a
        # faithful record of what the customer tried to order and ensures a
        # failed (stockout) order still carries at least one item document,
        # consistent with the schema's items.minItems requirement.
        items.append({
            "product_id": product_id,
            "qty": qty,
            "unit_price_paise": product["unit_price_paise"],
            "line_total_paise": product["unit_price_paise"] * qty,
            "allocations": [],  # filled in after confirmation, for allocated items
        })
        if plan is None:
            stockout_product = product_id
            break
        allocation_plans[product_id] = plan

    order_total = sum(i["line_total_paise"] for i in items)
    status_history = [{"status": "placed", "at": placed_at, "note": None}]

    if stockout_product is not None:
        fail_at = placed_at + dt.timedelta(minutes=1)
        status_history.append({"status": "failed", "at": fail_at,
                                "note": f"stockout: insufficient stock for {stockout_product}"})
        order = {
            "_id": order_id, "customer_id": customer["_id"], "store_id": store_id,
            "address_id": customer["addresses"][0]["address_id"],
            "placed_at": placed_at, "status": "failed", "status_history": status_history,
            "items": items, "order_total_paise": order_total,
            "cancellation": None, "rider_id": None,
        }
        state.orders.append(order)
        return order

    # ---- confirm: apply reservations ----
    confirm_at = placed_at + dt.timedelta(minutes=rng.randint(1, 3))
    status_history.append({"status": "confirmed", "at": confirm_at, "note": None})
    for item in items:
        plan = allocation_plans[item["product_id"]]
        for batch, take in plan:
            batch["reserved_units"] += take
            item["allocations"].append({"batch_id": batch["_id"], "qty": take})

    def release_reservations():
        for item in items:
            for alloc in item["allocations"]:
                b = next(bb for bb in state.inventory_batches if bb["_id"] == alloc["batch_id"])
                b["reserved_units"] -= alloc["qty"]

    # ---- payment ----
    payment_id = state.payment_counter.next()
    method = weighted_choice(rng, PAYMENT_METHOD_WEIGHTS)
    captured = rng.random() < 0.93
    payment = {
        "_id": payment_id, "order_id": order_id, "amount_paise": order_total,
        "method": method, "attempted_at": confirm_at,
        "status": "captured" if captured else "failed",
        "captured_at": confirm_at + dt.timedelta(seconds=30) if captured else None,
        "failure_reason": None if captured else rng.choice(PAYMENT_FAILURE_REASONS),
    }
    state.payments.append(payment)

    if not captured:
        release_reservations()
        cancel_at = confirm_at + dt.timedelta(minutes=1)
        status_history.append({"status": "cancelled", "at": cancel_at, "note": "payment failed"})
        order = {
            "_id": order_id, "customer_id": customer["_id"], "store_id": store_id,
            "address_id": customer["addresses"][0]["address_id"],
            "placed_at": placed_at, "status": "cancelled", "status_history": status_history,
            "items": items, "order_total_paise": order_total,
            "cancellation": {"cancelled_at": cancel_at, "reason": "payment failed"}, "rider_id": None,
        }
        state.orders.append(order)
        return order

    # ---- picking / packed ----
    picking_at = payment["captured_at"] + dt.timedelta(minutes=rng.randint(2, 5))
    packed_at = picking_at + dt.timedelta(minutes=rng.randint(3, 8))
    status_history.append({"status": "picking", "at": picking_at, "note": None})
    status_history.append({"status": "packed", "at": packed_at, "note": None})

    # ---- rare pre-dispatch cancellation ----
    if rng.random() < 0.02:
        release_reservations()
        cancel_at = packed_at + dt.timedelta(minutes=rng.randint(1, 5))
        status_history.append({"status": "cancelled", "at": cancel_at, "note": "customer cancelled after payment"})
        order = {
            "_id": order_id, "customer_id": customer["_id"], "store_id": store_id,
            "address_id": customer["addresses"][0]["address_id"],
            "placed_at": placed_at, "status": "cancelled", "status_history": status_history,
            "items": items, "order_total_paise": order_total,
            "cancellation": {"cancelled_at": cancel_at, "reason": "customer cancelled after payment"},
            "rider_id": None,
        }
        state.orders.append(order)
        refund_id = state.return_counter.next()
        state.returns_refunds.append({
            "_id": refund_id, "order_id": order_id, "payment_id": payment_id,
            "type": "refund", "reason": "order cancelled after payment captured",
            "requested_at": cancel_at, "items": None,
            "refund_amount_paise": order_total, "refund_status": "processed",
            "processed_at": cancel_at + dt.timedelta(hours=1), "restock_batch_id": None,
        })
        return order

    # ---- dispatch ----
    riders = state.riders_by_store.get(store_id, [])
    rider = rng.choice(riders) if riders else None
    dispatch_at = packed_at + dt.timedelta(minutes=rng.randint(2, 6))
    status_history.append({"status": "dispatched", "at": dispatch_at, "note": None})
    for item in items:
        for alloc in item["allocations"]:
            b = next(bb for bb in state.inventory_batches if bb["_id"] == alloc["batch_id"])
            b["reserved_units"] -= alloc["qty"]
            state.record_movement(b, "dispatch", -alloc["qty"], dispatch_at, "order", order_id)

    sla = rng.choice([30, 45, 60])
    delivery_id = state.delivery_counter.next()
    delivered = rng.random() < 0.90
    if delivered:
        minutes = max(10, int(rng.gauss(sla * 0.8, sla * 0.3)))
        delivered_at = dispatch_at + dt.timedelta(minutes=minutes)
        delivery = {
            "_id": delivery_id, "order_id": order_id, "rider_id": rider["_id"] if rider else None,
            "store_id": store_id, "attempt_number": 1, "dispatched_at": dispatch_at,
            "delivered_at": delivered_at, "status": "delivered", "failure_reason": None,
            "sla_minutes_target": sla, "delivered_in_minutes": minutes,
        }
        state.deliveries.append(delivery)
        status_history.append({"status": "delivered", "at": delivered_at, "note": None})
        order_status = "delivered"
        final_rider = rider["_id"] if rider else None
    else:
        fail_reason = rng.choice(DELIVERY_FAILURE_REASONS)
        fail_time = dispatch_at + dt.timedelta(minutes=rng.randint(20, 50))
        delivery = {
            "_id": delivery_id, "order_id": order_id, "rider_id": rider["_id"] if rider else None,
            "store_id": store_id, "attempt_number": 1, "dispatched_at": dispatch_at,
            "delivered_at": None, "status": "failed", "failure_reason": fail_reason,
            "sla_minutes_target": sla, "delivered_in_minutes": None,
        }
        state.deliveries.append(delivery)
        # second attempt, mostly succeeds
        retry_dispatch = fail_time + dt.timedelta(minutes=rng.randint(30, 90))
        if rng.random() < 0.80:
            minutes = max(10, int(rng.gauss(sla * 0.8, sla * 0.3)))
            delivered_at = retry_dispatch + dt.timedelta(minutes=minutes)
            delivery2 = {
                "_id": state.delivery_counter.next(), "order_id": order_id,
                "rider_id": rider["_id"] if rider else None, "store_id": store_id,
                "attempt_number": 2, "dispatched_at": retry_dispatch,
                "delivered_at": delivered_at, "status": "delivered", "failure_reason": None,
                "sla_minutes_target": sla, "delivered_in_minutes": minutes,
            }
            state.deliveries.append(delivery2)
            status_history.append({"status": "delivered", "at": delivered_at, "note": "delivered on 2nd attempt"})
            order_status = "delivered"
        else:
            # permanently failed: return stock, refund captured payment
            final_fail_at = retry_dispatch + dt.timedelta(minutes=30)
            status_history.append({"status": "failed", "at": final_fail_at, "note": f"delivery failed: {fail_reason}"})
            order_status = "failed"
            for item in items:
                for alloc in item["allocations"]:
                    b = next(bb for bb in state.inventory_batches if bb["_id"] == alloc["batch_id"])
                    state.record_movement(b, "return_restock", alloc["qty"], final_fail_at, "order", order_id,
                                           reason="undelivered - stock returned to store")
            refund_id = state.return_counter.next()
            state.returns_refunds.append({
                "_id": refund_id, "order_id": order_id, "payment_id": payment_id,
                "type": "refund", "reason": "delivery permanently failed",
                "requested_at": final_fail_at, "items": None,
                "refund_amount_paise": order_total, "refund_status": "processed",
                "processed_at": final_fail_at + dt.timedelta(hours=2), "restock_batch_id": None,
            })
        final_rider = rider["_id"] if rider else None

    order = {
        "_id": order_id, "customer_id": customer["_id"], "store_id": store_id,
        "address_id": customer["addresses"][0]["address_id"],
        "placed_at": placed_at, "status": order_status, "status_history": status_history,
        "items": items, "order_total_paise": order_total,
        "cancellation": None, "rider_id": final_rider,
    }
    state.orders.append(order)

    # ---- rare post-delivery return (only if delivered) ----
    if order_status == "delivered" and rng.random() < 0.03:
        delivered_event = next(h for h in reversed(status_history) if h["status"] == "delivered")
        requested_at = delivered_event["at"] + dt.timedelta(hours=rng.randint(2, 48))
        ret_item = rng.choice(items)
        qty_returned = min(ret_item["qty"], rng.randint(1, ret_item["qty"]))
        refund_amount = (ret_item["line_total_paise"] * qty_returned) // ret_item["qty"]
        restock_batch_id = ret_item["allocations"][0]["batch_id"] if ret_item["allocations"] else None
        refund_status = weighted_choice(rng, [("processed", 80), ("pending", 15), ("rejected", 5)])
        processed_at = requested_at + dt.timedelta(hours=6) if refund_status == "processed" else None
        refund_id = state.return_counter.next()
        state.returns_refunds.append({
            "_id": refund_id, "order_id": order_id, "payment_id": payment_id,
            "type": "return_and_refund", "reason": rng.choice(RETURN_REASONS),
            "requested_at": requested_at,
            "items": [{"product_id": ret_item["product_id"], "qty": qty_returned}],
            "refund_amount_paise": refund_amount, "refund_status": refund_status,
            "processed_at": processed_at,
            "restock_batch_id": restock_batch_id if refund_status == "processed" else None,
        })
        if refund_status == "processed" and restock_batch_id:
            b = next(bb for bb in state.inventory_batches if bb["_id"] == restock_batch_id)
            state.record_movement(b, "return_restock", qty_returned, processed_at, "order", order_id,
                                   reason="customer return restocked")

    return order


# --------------------------------------------------------------------------
# Opening stock, reorder points, expiry sweep
# --------------------------------------------------------------------------

OPENING_STOCK_QTY = 40
REORDER_POINT_FLOOR = 8
REORDER_QTY_FLOOR = 30
EWMA_ALPHA = 0.3


def seed_opening_stock(state):
    """Create one opening purchase_order + batch per (store, product), in
    store-then-product order, so batch numbering is deterministic and the
    demo combination (DS001, SKU0001) becomes B001 as required."""
    seed_time = to_utc(ist_datetime(START_DATE, 6, 0))
    for store in state.stores:
        for product in state.products:
            is_demo = (store["_id"] == DEMO_STORE_ID and product["_id"] == DEMO_PRODUCT_ID)
            qty = DEMO_RECEIVED_QTY if is_demo else OPENING_STOCK_QTY
            supplier = state.supplier_for(product["category"])
            unit_cost = int(product["unit_price_paise"] * 0.6)
            po = {
                "_id": state.po_counter.next(), "supplier_id": supplier["_id"],
                "store_id": store["_id"], "status": "received",
                "placed_at": seed_time - dt.timedelta(days=1),
                "expected_delivery_at": seed_time,
                "created_from_reorder": False,
                "lines": [{"product_id": product["_id"], "ordered_qty": qty,
                           "received_qty": qty, "unit_cost_paise": unit_cost}],
            }
            state.purchase_orders.append(po)
            state.create_batch(
                product_id=product["_id"], store_id=store["_id"],
                supplier_id=supplier["_id"], po_id=po["_id"], po_line_index=0,
                qty=qty, unit_cost=unit_cost, received_at=seed_time, is_demo=is_demo,
            )
            state.demand_ewma[(store["_id"], product["_id"])] = 2.0  # initial guess


def end_of_day_inventory_check(state, day):
    """Reorder-point replenishment and expiry write-offs, run once per day."""
    day_end = to_utc(ist_datetime(day, 23, 59))

    # 1. receive any purchase orders whose lead time has elapsed
    for po in state.purchase_orders:
        if po["status"] == "open" and po["expected_delivery_at"] <= day_end:
            state.receive_purchase_order(po)

    for store in state.stores:
        for product in state.products:
            # Note: the demo batch (B001, DS001/SKU0001) lives outside
            # batches_by_sp entirely (see create_batch's is_demo branch), so
            # it is automatically excluded from both the expiry sweep and
            # the reorder-availability sum below without special-casing here.
            # Ordinary replenishment for this store/product cell proceeds
            # normally once its own (non-demo) batches run low.
            key = (store["_id"], product["_id"])
            batches = state.batches_by_sp.get(key, [])

            # 2. expiry write-off (skip batches with an open reservation)
            for b in batches:
                if b["status"] == "active" and b["expiry_at"] <= day_end and b["reserved_units"] == 0:
                    remaining = b["current_units"]
                    if remaining > 0:
                        state.record_movement(b, "write_off", -remaining, b["expiry_at"],
                                               "manual", "expiry_sweep", reason="expired")
                    b["status"] = "expired"

            # 3. reorder-point check
            available = sum(b["current_units"] - b["reserved_units"] for b in batches
                             if b["status"] == "active")
            ewma = state.demand_ewma.get(key, 2.0)
            reorder_point = max(REORDER_POINT_FLOOR, round(ewma * 3))
            if available < reorder_point and key not in state.open_po_by_sp:
                reorder_qty = max(REORDER_QTY_FLOOR, round(ewma * 12))
                placed_at = to_utc(ist_datetime(day, 20, 0))
                state.create_purchase_order(store["_id"], product["_id"], reorder_qty, placed_at)


def update_demand_ewma(state, day_dispatch_totals):
    for key, total in day_dispatch_totals.items():
        prev = state.demand_ewma.get(key, 2.0)
        state.demand_ewma[key] = EWMA_ALPHA * total + (1 - EWMA_ALPHA) * prev
    # keys with no dispatch today decay slowly
    for key in state.demand_ewma:
        if key not in day_dispatch_totals:
            state.demand_ewma[key] *= (1 - EWMA_ALPHA * 0.3)


# --------------------------------------------------------------------------
# Main simulation loop
# --------------------------------------------------------------------------

def daterange(start, end):
    d = start
    while d <= end:
        yield d
        d += dt.timedelta(days=1)


def run_simulation(seed, order_target):
    rng = random.Random(seed)
    random.seed(seed)

    products = build_products()
    stores = build_stores()
    suppliers = build_suppliers()
    riders = build_riders(stores, rng)
    customers, customers_by_store = build_customers(stores, rng)

    state = SimState(products, stores, suppliers, riders, customers, customers_by_store, rng)
    seed_opening_stock(state)

    # Inject the brief's demonstration case as the very first order
    # (unconditionally O0001), before any randomly-timed order can claim
    # that ID. This does not depend on the random per-store order volume
    # on day 1, which can legitimately be zero for any given store.
    demo_store = next(s for s in stores if s["_id"] == DEMO_STORE_ID)
    demo_customer = next(c for c in state.customers if c["_id"] == DEMO_CUSTOMER_ID)
    demo_order = simulate_order(
        state, demo_store, ist_datetime(START_DATE, 9, 5),
        forced_item=(DEMO_PRODUCT_ID, DEMO_ORDER_QTY),
        forced_customer=demo_customer, is_demo_order=True,
    )
    assert demo_order["_id"] == "O0001"

    n_days = (END_DATE - START_DATE).days + 1
    store_weights = {s["_id"]: len(customers_by_store[s["_id"]]) for s in stores}
    total_weight = sum(store_weights.values())
    daily_target_per_weight = order_target / n_days / total_weight

    for day in daterange(START_DATE, END_DATE):
        weekday_mult = 1.25 if day.weekday() >= 5 else 1.0  # weekends busier
        day_dispatch_totals = {}

        for store in stores:
            open_t, close_t = store_operating_window(store, day)
            mean_orders = daily_target_per_weight * store_weights[store["_id"]] * weekday_mult
            # simple Poisson-ish draw without numpy
            n_orders = 0
            L = pow(2.718281828, -mean_orders)
            p = 1.0
            while True:
                p *= rng.random()
                if p <= L:
                    break
                n_orders += 1

            for _ in range(n_orders):
                hour = pick_order_hour(rng)
                if not within_hours(hour, open_t, close_t):
                    continue
                minute = rng.randint(0, 59)
                placed_at_ist = ist_datetime(day, hour, minute)

                order = simulate_order(state, store, placed_at_ist)
                for item in order["items"]:
                    for alloc in item.get("allocations", []):
                        b = next((bb for bb in state.inventory_batches if bb["_id"] == alloc["batch_id"]), None)
                        if b:
                            key = (b["store_id"], b["product_id"])
                            day_dispatch_totals[key] = day_dispatch_totals.get(key, 0) + alloc["qty"]

        update_demand_ewma(state, day_dispatch_totals)
        end_of_day_inventory_check(state, day)

    return state


# --------------------------------------------------------------------------
# Export
# --------------------------------------------------------------------------

def strip_internal_fields(doc):
    return {k: v for k, v in doc.items() if not k.startswith("_") or k == "_id"}


def export_collection(name, docs, out_dir):
    cleaned = [strip_internal_fields(d) for d in docs]
    path = os.path.join(out_dir, f"{name}.json")
    with open(path, "w") as f:
        f.write(json_util.dumps(cleaned, indent=2, json_options=json_util.RELAXED_JSON_OPTIONS))
    return len(cleaned)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--order-target", type=int, default=ORDER_TARGET)
    parser.add_argument("--out-dir", default=OUT_DIR)
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    state = run_simulation(args.seed, args.order_target)

    counts = {}
    counts["customers"] = export_collection("customers", state.customers, args.out_dir)
    counts["products"] = export_collection("products", state.products, args.out_dir)
    counts["dark_stores"] = export_collection("dark_stores", state.stores, args.out_dir)
    counts["suppliers"] = export_collection("suppliers", state.suppliers, args.out_dir)
    counts["riders"] = export_collection("riders", state.riders, args.out_dir)
    counts["purchase_orders"] = export_collection("purchase_orders", state.purchase_orders, args.out_dir)
    counts["inventory_batches"] = export_collection("inventory_batches", state.inventory_batches, args.out_dir)
    counts["inventory_movements"] = export_collection("inventory_movements", state.inventory_movements, args.out_dir)
    counts["orders"] = export_collection("orders", state.orders, args.out_dir)
    counts["payments"] = export_collection("payments", state.payments, args.out_dir)
    counts["deliveries"] = export_collection("deliveries", state.deliveries, args.out_dir)
    counts["returns_refunds"] = export_collection("returns_refunds", state.returns_refunds, args.out_dir)

    settings = {
        "seed": args.seed,
        "order_target": args.order_target,
        "start_date": str(START_DATE),
        "end_date": str(END_DATE),
        "demo_case": {
            "product_id": DEMO_PRODUCT_ID, "store_id": DEMO_STORE_ID,
            "batch_id": state.demo_batch_id, "order_id": "O0001",
            "received_qty": DEMO_RECEIVED_QTY, "dispatched_qty": DEMO_ORDER_QTY,
            "expected_remaining": DEMO_RECEIVED_QTY - DEMO_ORDER_QTY,
        },
        "row_counts": counts,
    }
    with open(os.path.join(args.out_dir, "generation_settings.json"), "w") as f:
        json.dump(settings, f, indent=2)

    print(json.dumps(settings, indent=2))


if __name__ == "__main__":
    main()
