# Dark Batch — Schema Design

Fictional quick-commerce ("q-commerce") operator running dark stores in Delhi NCR.
Domain: inventory replenishment, batch expiry (FEFO), order fulfilment, dispatch.

## Collections (12)

### Master collections
| Collection | Represents |
|---|---|
| `customers` | One customer, with embedded delivery addresses |
| `products` | One SKU: category, pack size, unit price, shelf life, storage class |
| `dark_stores` | One fulfilment site: location, operating hours |
| `suppliers` | One supplier |
| `riders` | One rider: assigned store, shift |

### Inventory collections
| Collection | Represents |
|---|---|
| `purchase_orders` | One order placed with a supplier for a store, embedded SKU lines |
| `inventory_batches` | One received batch of one SKU at one store |
| `inventory_movements` | One signed stock change linked to a batch and its source event |

### Fulfilment collections
| Collection | Represents |
|---|---|
| `orders` | One customer order: embedded items, batch allocations, price snapshots, status history |
| `payments` | One payment attempt, linked to an order |
| `deliveries` | One delivery attempt, linked to an order and rider |
| `returns_refunds` | One case linked to an order and, when applicable, a captured payment |

## ID scheme

All IDs are short, stable, human-readable strings (not auto-generated ObjectIds), so
they can be referenced directly in queries, docs and the viva — matching the brief's
own worked example (`B001`, `O001`).

| Collection | ID prefix | Example |
|---|---|---|
| customers | CUST | CUST0001 |
| products | SKU | SKU0001 |
| dark_stores | DS | DS001 |
| suppliers | SUP | SUP001 |
| riders | RID | RID001 |
| purchase_orders | PO | PO00001 |
| inventory_batches | B | B001 |
| inventory_movements | MOV | MOV0000001 |
| orders | O | O0001 |
| payments | PAY | PAY00001 |
| deliveries | DEL | DEL00001 |
| returns_refunds | RET | RET00001 |

All dates are stored as BSON Date in UTC. Operating hours / "time of day" business logic
is evaluated in India Standard Time (UTC+5:30) and converted to UTC for storage. Money is
stored as integer paise (no floats) in fields suffixed `_paise`.

## Embedding vs referencing rationale

**Embedded (read with the parent, not independently queried):**
- `customers.addresses` — small, bounded array, always read with the customer.
- `products.*` — flat SKU attributes, no need for a separate collection.
- `dark_stores.operating_hours` — single sub-document, always read with the store.
- `purchase_orders.lines` — SKU lines are meaningless without their parent PO; bounded
  (few SKUs per PO).
- `orders.items`, `orders.items[].allocations`, `orders.status_history` — line items and
  lifecycle events are always read together with the order; this is the single most
  important embedding decision in the design, because an order's items, their batch
  allocations and its status history are read as one unit on every order lookup and are
  never queried independently of the order.

**Referenced (shared across documents, independently queried, or unbounded growth):**
- `inventory_batches` references `products`, `dark_stores`, `suppliers`, and
  `purchase_orders` (by ID + line index) — a batch is a long-lived, independently
  queried entity (FEFO allocation scans across many batches for one SKU/store).
- `inventory_movements` references `inventory_batches` — this is an append-only,
  unbounded ledger; embedding it inside `inventory_batches` would make batch documents
  grow without bound and would prevent the global reconciliation queries the brief asks
  for.
- `orders` references `customers`, `dark_stores`, and (once assigned) `riders` — these
  are shared, long-lived entities reused across many orders.
- `payments`, `deliveries`, `returns_refunds` are kept as separate collections, each
  referencing `orders` by ID, because the brief explicitly calls them out as
  "independently queried attempts": a payment can be retried, a delivery can be
  reattempted, and a return/refund is resolved on its own timeline — none of these are
  1:1 append-safe sub-documents of an order the way status history is.
- `inventory_batches.allocations` are **not** embedded as a reverse-list on the batch;
  instead each order item carries `allocations: [{batch_id, qty}]`. An order item can
  draw units from more than one eligible batch (FEFO may need to split across batches
  when one batch doesn't have enough remaining stock), so this is stored as an array on
  the item, pointing out to the batches, rather than batches holding a growing list of
  every order that ever drew from them.

## Reservation vs physical stock (how the FEFO/reservation rule is modelled)

Each `inventory_batches` document carries two counters:
- `current_units` — physical, on-hand units. Only changed by `inventory_movements`
  events of type `receipt`, `dispatch`, `write_off`, `return_restock`. This is the
  quantity the reconciliation rule applies to: receipts + restocks − dispatches −
  write-offs = `current_units`.
- `reserved_units` — units provisionally held for accepted-but-not-yet-dispatched
  orders. Incremented when an order is accepted (status → confirmed) and its items are
  FEFO-allocated; decremented when the order is cancelled before dispatch (release) or
  when it is dispatched (at which point the reservation is converted into a physical
  `dispatch` movement).

`available_units = current_units − reserved_units` is what replenishment and new-order
allocation check against. Reservation and release are **not** written to
`inventory_movements` (the brief lists receipt/dispatch/write-off as the movement
events) — they are recorded only in the order's own `status_history`, consistent with
"read line items and lifecycle events with their parent order."

## FEFO tie-breaker

When two or more eligible batches share the same `expiry_at`, allocate from the batch
with the earlier `received_at`; if still tied, allocate from the batch with the
lexicographically smaller `_id` (batch IDs are assigned in receipt order, so this is a
stable, deterministic tie-breaker).
