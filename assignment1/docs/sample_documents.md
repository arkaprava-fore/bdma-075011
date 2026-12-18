# Dark Batch — Sample Documents

One representative document per collection, taken directly from the generated dataset (seed=42).

## `customers`

```json
{
  "_id": "CUST0002",
  "name": "Pari Mukherjee",
  "phone": "+91-9168212356",
  "email": "user2@example-mail.com",
  "registered_at": {
    "$date": "2025-11-13T00:00:00Z"
  },
  "status": "active",
  "addresses": [
    {
      "address_id": "ADDR1",
      "label": "home",
      "line1": "Flat 196, Tower E",
      "locality": "DLF Cyber City",
      "city": "Gurugram",
      "pincode": "171348",
      "lat": 28.500097841668126,
      "lng": 77.10068317457451,
      "is_default": true
    }
  ]
}
```

## `products`

```json
{
  "_id": "SKU0002",
  "name": "Curd Cup 400 g",
  "category": "Dairy",
  "pack_size": "400 g",
  "unit_price_paise": 4500,
  "shelf_life_days": 7,
  "storage_class": "chilled",
  "is_active": true,
  "created_at": {
    "$date": "2025-12-15T00:00:00Z"
  }
}
```

## `dark_stores`

```json
{
  "_id": "DS002",
  "name": "Cyber City Dark Store",
  "city": "Gurugram",
  "locality": "DLF Cyber City",
  "lat": 28.495,
  "lng": 77.089,
  "delivery_radius_km": 4.0,
  "operating_hours": {
    "open": "07:00",
    "close": "23:30",
    "timezone": "Asia/Kolkata"
  },
  "is_active": true
}
```

## `suppliers`

```json
{
  "_id": "SUP002",
  "name": "Fresh Farm Produce Co.",
  "category_focus": [
    "Fruits & Vegetables"
  ],
  "contact_phone": "+91-11-41419610",
  "lead_time_days": 1,
  "is_active": true
}
```

## `riders`

```json
{
  "_id": "RID002",
  "name": "Arjun Singh",
  "phone": "+91-9826600539",
  "assigned_store_id": "DS001",
  "shift": {
    "start": "07:00",
    "end": "15:00"
  },
  "status": "active",
  "joined_at": {
    "$date": "2025-12-01T00:00:00Z"
  }
}
```

## `purchase_orders`

```json
{
  "_id": "PO00002",
  "supplier_id": "SUP001",
  "store_id": "DS001",
  "status": "received",
  "placed_at": {
    "$date": "2025-12-31T00:30:00Z"
  },
  "expected_delivery_at": {
    "$date": "2026-01-01T00:30:00Z"
  },
  "created_from_reorder": false,
  "lines": [
    {
      "product_id": "SKU0002",
      "ordered_qty": 40,
      "received_qty": 40,
      "unit_cost_paise": 2700
    }
  ]
}
```

## `inventory_batches`

```json
{
  "_id": "B002",
  "product_id": "SKU0002",
  "store_id": "DS001",
  "supplier_id": "SUP001",
  "purchase_order_id": "PO00002",
  "po_line_index": 0,
  "received_qty": 40,
  "current_units": 0,
  "reserved_units": 0,
  "unit_cost_paise": 2700,
  "received_at": {
    "$date": "2026-01-01T00:30:00Z"
  },
  "expiry_at": {
    "$date": "2026-01-08T00:30:00Z"
  },
  "status": "expired"
}
```

## `inventory_movements`

```json
{
  "_id": "MOV0000002",
  "batch_id": "B002",
  "product_id": "SKU0002",
  "store_id": "DS001",
  "movement_type": "receipt",
  "qty_delta": 40,
  "event_time": {
    "$date": "2026-01-01T00:30:00Z"
  },
  "source_ref": {
    "type": "purchase_order",
    "id": "PO00002"
  },
  "resulting_balance": 40,
  "reason": null
}
```

## `orders`

```json
{
  "_id": "O0002",
  "customer_id": "CUST0300",
  "store_id": "DS001",
  "address_id": "ADDR1",
  "placed_at": {
    "$date": "2026-01-01T15:31:00Z"
  },
  "status": "failed",
  "status_history": [
    {
      "status": "placed",
      "at": {
        "$date": "2026-01-01T15:31:00Z"
      },
      "note": null
    },
    {
      "status": "confirmed",
      "at": {
        "$date": "2026-01-01T15:32:00Z"
      },
      "note": null
    },
    {
      "status": "picking",
      "at": {
        "$date": "2026-01-01T15:37:30Z"
      },
      "note": null
    },
    {
      "status": "packed",
      "at": {
        "$date": "2026-01-01T15:45:30Z"
      },
      "note": null
    },
    {
      "status": "dispatched",
      "at": {
        "$date": "2026-01-01T15:47:30Z"
      },
      "note": null
    },
    {
      "status": "failed",
      "at": {
        "$date": "2026-01-01T18:14:30Z"
      },
      "note": "delivery failed: address not found"
    }
  ],
  "items": [
    {
      "product_id": "SKU0033",
      "qty": 1,
      "unit_price_paise": 15000,
      "line_total_paise": 15000,
      "allocations": [
        {
          "batch_id": "B033",
          "qty": 1
        }
      ]
    },
    {
      "product_id": "SKU0007",
      "qty": 1,
      "unit_price_paise": 3500,
      "line_total_paise": 3500,
      "allocations": [
        {
          "batch_id": "B007",
          "qty": 1
        }
      ]
    },
    {
      "product_id": "SKU0020",
      "qty": 2,
      "unit_price_paise": 25000,
      "line_total_paise": 50000,
      "allocations": [
        {
          "batch_id": "B020",
          "qty": 2
        }
      ]
    }
  ],
  "order_total_paise": 68500,
  "cancellation": null,
  "rider_id": "RID005"
}
```

## `payments`

```json
{
  "_id": "PAY00002",
  "order_id": "O0002",
  "amount_paise": 68500,
  "method": "UPI",
  "attempted_at": {
    "$date": "2026-01-01T15:32:00Z"
  },
  "status": "captured",
  "captured_at": {
    "$date": "2026-01-01T15:32:30Z"
  },
  "failure_reason": null
}
```

## `deliveries`

```json
{
  "_id": "DEL00002",
  "order_id": "O0002",
  "rider_id": "RID005",
  "store_id": "DS001",
  "attempt_number": 1,
  "dispatched_at": {
    "$date": "2026-01-01T15:47:30Z"
  },
  "delivered_at": null,
  "status": "failed",
  "failure_reason": "address not found",
  "sla_minutes_target": 45,
  "delivered_in_minutes": null
}
```

## `returns_refunds`

```json
{
  "_id": "RET00002",
  "order_id": "O0022",
  "payment_id": "PAY00020",
  "type": "return_and_refund",
  "reason": "missing item",
  "requested_at": {
    "$date": "2026-01-05T08:33:30Z"
  },
  "items": [
    {
      "product_id": "SKU0025",
      "qty": 1
    }
  ],
  "refund_amount_paise": 11000,
  "refund_status": "processed",
  "processed_at": {
    "$date": "2026-01-05T14:33:30Z"
  },
  "restock_batch_id": "B136"
}
```
