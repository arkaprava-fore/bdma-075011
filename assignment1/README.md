# Dark Batch — BDMA Assignment 1

[MongoDB screenshots](results/screenshots/) show the saved query outputs, reference checks and batch reconciliation.

[Research report](075011_ArkapravaDey_Assignment1_Research_Report.pdf) · [MongoDB queries](scripts/05_queries.js) · [Recorded output](results/query_outputs/05_queries_output.txt) · [Quality logs](results/quality_logs/)

## Operational findings

**Payment failures account for most cancellations.** Of 1,052 synthetic orders, 85 were cancelled (8.1%). Grouping the [order records](data/raw/orders.json) by cancellation reason gives 64 payment failures and 21 customer cancellations after payment. Payment failures represent 75.3% of cancellations. Review failed payment attempts before changing the cancellation policy. The data does not establish why those payments failed.

**DS001 is the first store to review for late deliveries.** It met the promised time on 112 of 151 completed deliveries (74.2%), compared with 93 of 112 at DS004 (83.0%). DS001 also had the most late deliveries (39). Compare picking and dispatch times at the two stores before changing staffing. Q6 excludes failed and cancelled orders.

![On-time delivery rates by store](results/04_delivery_sla_by_store.png)

**Expiry exposure is similar across stores.** Q3 identified 2,150 active units due to expire within ten days of the June 30 snapshot. Exposure ranged from 355 to 360 units per store. Apply the same earliest-expiry-first picking check across all six locations. These figures measure stock at risk, not actual waste.

| Evidence | What it checks |
| --- | --- |
| [Dairy prices](results/01_active_dairy_prices.png) | Q2 selects and sorts five active dairy products. |
| [Expiry by store](results/02_expiry_exposure_by_store.png) | Q3 sums units in eligible batches. |
| [Cancellation reasons](results/03_cancellation_reasons.png) | The two reason counts reconcile to Q4's 85 cancellations. |
| [Delivery performance](results/04_delivery_sla_by_store.png) | Q6 compares completed deliveries with each delivery's time target. |
| [Batch B001](results/05_batch_b001_stock_trace.png) | The [movement log](results/query_outputs/06_batch_trace_output.txt) shows 20 received, 2 dispatched and 18 remaining. |

These findings illustrate decisions in a simulated network. AI assistance also supported the figure preparation and interpretation of the recorded outputs.


An original MongoDB database for a **fictional** quick-commerce ("q-commerce") operator
running dark stores in Delhi NCR (Jan–Jun 2026). Covers inventory replenishment, batch
expiry (FEFO), order fulfilment and dispatch. All data is synthetic.

**My contribution.** I selected the Dark Batch topic, defined the project scope and submission requirements, and published the repository.

## AI assistance

I used Claude to develop and test the initial Python and MongoDB implementation. I used ChatGPT Codex to review and improve the validation checks and verify the workflow end to end.

## Results at a glance

- **1,052 synthetic orders** across six dark stores, generated with seed 42.
- **2,341 batches reconciled** against the inventory movement ledger. The [worked trace](results/query_outputs/06_batch_trace_output.txt) shows batch B001 receiving 20 units and dispatching two to order O0001, leaving 18.
- **Zero findings across 11 quality checks** in [staging](results/quality_logs/staging_data_quality_log.txt) and [clean data](results/quality_logs/clean_data_quality_log.txt). The [fixture run](results/quality_logs/test_fixture_data_quality_log_after_treatment.txt) records two allocation cases still flagged for manual review.
- The [reference audit](results/quality_logs/clean_reference_integrity.txt) checks links across inventory movements, orders, deliveries, payments and refunds. See the [query outputs](results/query_outputs/05_queries_output.txt) for the assignment demonstrations.

## Core relationships

Order items and their batch allocations are embedded inside an order. The diagram shows collection references, including the link from each embedded allocation to its inventory batch.

```mermaid
erDiagram
    direction TB
    SUPPLIER ||--o{ PURCHASE_ORDER : receives
    PURCHASE_ORDER ||--o{ INVENTORY_BATCH : supplies
    INVENTORY_BATCH ||--o{ STOCK_MOVEMENT : records
    CUSTOMER ||--o{ CUSTOMER_ORDER : places
    INVENTORY_BATCH }o--o{ CUSTOMER_ORDER : "linked via allocations"
```

The [full schema](docs/schema_design.md) covers all 12 collections. See the [data dictionary](docs/data_dictionary.md) and [sample documents](docs/sample_documents.md) for field details.

## Reproduce on Windows

With Python, MongoDB Community Server and `mongosh` on PATH, run these commands from the repository root.

```powershell
python -m pip install -r assignment1/requirements.txt
powershell -NoProfile -ExecutionPolicy Bypass -File assignment1/run_all.ps1
```

The runner starts a dedicated local MongoDB instance on an available port, regenerates the seed-42 data and refreshes the saved logs. Loaders reset the project databases inside that disposable instance. The script stops its MongoDB process and prints the temporary data directory at the end. For individual Linux or Windows commands, see [Run order](#run-order-clean-checkout--queries).

## Tested environment versions

| Tool | Version |
|---|---|
| OS | Ubuntu 24.04.5 LTS (x86_64) |
| Python | 3.13.18 |
| pymongo | 4.20.3 |
| MongoDB server (`mongod`) | 8.3.18 |
| `mongosh` | 2.14.4 |

MongoDB was installed from conda-forge (`micromamba create -p ./mongo_env -c conda-forge
mongodb`) and `mongosh` via `npm install -g mongosh`, since this environment's package
registry did not carry MongoDB's own `.deb` repository. A compatible MongoDB Community
Server and `mongosh` can run the workflow — only the install method
differs, not the commands below.

The updated workflow was also verified on Windows with Python 3.12.10, pymongo 4.20.3,
MongoDB 9.0.8, and mongosh 2.14.2. See the saved staging, clean, and fixture logs.

## Repository layout

```
assignment1/
├── README.md                      (this file)
├── requirements.txt               pinned Python dependency
├── run_all.ps1                     Windows reproduction entry point
├── data/
│   ├── raw/                       generator output: Extended JSON per collection + generation_settings.json
│   └── test_fixture/              SEPARATELY LABELLED deliberately-malformed records (see docs below)
├── scripts/
│   ├── generate_data.py           synthetic data generator (Python)
│   ├── build_test_fixture.py      builds the deliberately-malformed test fixture
│   ├── 00_load_test_fixture.js    loads the test fixture into dark_batch_test_fixture
│   ├── 01_load_staging.js         loads data/raw/*.json into dark_batch_staging
│   ├── 02_profile_staging.js      profiles the raw staging data (counts, fields)
│   ├── 03_clean_and_build.js      staging -> dark_batch (clean), validators + indexes
│   ├── 04_data_quality_checks.js  the 11 data-quality rules, runs against any target DB
│   ├── 05_queries.js              the required query set
│   ├── 06_batch_trace.js          the batch B001 / order O0001 trace
│   └── 07_reference_integrity.js  read-only cross-collection reference audit
├── docs/
│   ├── schema_design.md           12 collections, embedding/referencing rationale
│   ├── data_dictionary.md         field-by-field dictionary (type, nullability, etc.)
│   ├── sample_documents.md        one real sample document per collection
│   └── environment_versions.md
└── results/
    ├── query_outputs/             actual mongosh output for every script above
    └── quality_logs/              staging, clean and fixture validation logs + README
```

## Database names

| Database | Purpose |
|---|---|
| `dark_batch_staging` | raw, immutable load of the generator's output — never modified in place |
| `dark_batch` | cleaned, analysis-ready database (validators + indexes) — this is what the queries run against |
| `dark_batch_test_fixture` | separate sandbox, loaded only from `data/test_fixture/`, used solely to prove the quality checks catch seeded problems |

## Generation settings

- **Seed:** `42` (fixed; `python3 scripts/generate_data.py --seed 42` reproduces the same JSON records and counts; byte representation may vary across platforms)
- **Simulated window:** 2026-01-01 to 2026-06-30 (event times are simulated dates in this window, not the real run date)
- **Order target:** ~1,000 orders (actual: 1,052 — Poisson-distributed daily volume lands close to, not exactly on, the target)
- **File format:** MongoDB Extended JSON (relaxed), one array-of-documents file per collection, via `bson.json_util`

## Expected row counts (seed=42)

| Collection | Count |
|---|---|
| customers | 350 |
| products | 37 |
| dark_stores | 6 |
| suppliers | 7 |
| riders | 32 |
| purchase_orders | 2,371 |
| inventory_batches | 2,341 |
| inventory_movements | 6,174 |
| orders | 1,052 |
| payments | 903 |
| deliveries | 885 |
| returns_refunds | 61 |

## Expected trace (the brief's worked example)

Batch **B001** (product `SKU0001`, "Toned Milk 500 ml", store `DS001`): receives **+20**
units, order **O0001** dispatches **-2** units, leaving **18** on hand. Verified by
`scripts/06_batch_trace.js` (output: `results/query_outputs/06_batch_trace_output.txt`).
Reconciliation (`sum(inventory_movements.qty_delta) == inventory_batches.current_units`)
holds for **all 2,341 batches**, not only B001.

## Run order (clean checkout → queries)

> **Run on a disposable local MongoDB instance.** The build and loader scripts drop
> the three named project databases before rebuilding them. Keep other data in a separate instance.

All commands assume a POSIX shell with `mongod` already running on `127.0.0.1:27017` and
`python3`/`mongosh` on `PATH`. PowerShell equivalents follow below.

```bash
cd assignment1

# 1. Generate the synthetic dataset (deterministic given --seed)
python3 scripts/generate_data.py --seed 42 --out-dir data/raw

# 2. Load the raw Extended JSON into a fresh staging database
mongosh scripts/01_load_staging.js

# 3. Profile the raw staging data (read-only)
mongosh "mongodb://127.0.0.1:27017/dark_batch_staging" scripts/02_profile_staging.js
mongosh "mongodb://127.0.0.1:27017/dark_batch_staging" scripts/04_data_quality_checks.js
mongosh "mongodb://127.0.0.1:27017/dark_batch_staging" scripts/07_reference_integrity.js

# 4. Build the clean, analysis-ready database (validators + indexes)
mongosh scripts/03_clean_and_build.js

# 5. Run data quality checks against the clean database (expect 0 issues on every rule)
mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts/04_data_quality_checks.js
mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts/07_reference_integrity.js

# 6. (Evidence that the checks work) build + load + check the deliberately-bad fixture
python3 scripts/build_test_fixture.py
mongosh scripts/00_load_test_fixture.js
mongosh "mongodb://127.0.0.1:27017/dark_batch_test_fixture" scripts/04_data_quality_checks.js
mongosh scripts/00_load_test_fixture.js   # reload fresh before showing the fix
mongosh --eval 'var APPLY_TREATMENT=true' "mongodb://127.0.0.1:27017/dark_batch_test_fixture" scripts/04_data_quality_checks.js

# 7. Required queries
mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts/05_queries.js

# 8. Advanced demonstration: the B001 / O0001 batch trace + reconciliation
mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts/06_batch_trace.js
```

### Windows PowerShell

```powershell
cd assignment1

python scripts\generate_data.py --seed 42 --out-dir data\raw

mongosh scripts\01_load_staging.js
mongosh "mongodb://127.0.0.1:27017/dark_batch_staging" scripts\02_profile_staging.js
mongosh "mongodb://127.0.0.1:27017/dark_batch_staging" scripts/04_data_quality_checks.js
mongosh scripts\03_clean_and_build.js
mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts\04_data_quality_checks.js
mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts\07_reference_integrity.js

python scripts\build_test_fixture.py
mongosh scripts\00_load_test_fixture.js
mongosh "mongodb://127.0.0.1:27017/dark_batch_test_fixture" scripts\04_data_quality_checks.js
mongosh scripts\00_load_test_fixture.js
mongosh --eval "var APPLY_TREATMENT=true" "mongodb://127.0.0.1:27017/dark_batch_test_fixture" scripts\04_data_quality_checks.js

mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts\05_queries.js
mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts\06_batch_trace.js
```

### Verifying into a completely fresh database

Every loader script (`01_load_staging.js`, `03_clean_and_build.js`,
`00_load_test_fixture.js`) **drops its target database first**, so reruns reset the project databases — there is no manual cleanup step. To verify from scratch on another machine:
point `mongod` at an empty `--dbpath`, then just run the commands above in order; the
row counts and the B001/O0001 trace should come out identical every time (seed-fixed).

## Dependencies

- Python 3.9+ with `pymongo` (`pip install pymongo`) — used only for `bson.json_util` to
  write/read Extended JSON; no live DB connection is made from Python in this assignment.
- MongoDB Community Server 7.x/8.x (or any server supporting `$jsonSchema` validators and
  `$expr` in filters) + `mongosh` 2.x.
- No other services or credentials are required; there is no `.env` file because nothing
  in this assignment uses network credentials — `mongod` runs locally with no auth
  configured, consistent with a local/pilot-scale dev setup.

## Known assumptions and limitations

- **Scale:** generated at the suggested pilot scale (~1,000 orders), not the optional
  50,000-order scale-up.
- **Stockouts:** modelled as orders that fail at the `placed` stage when FEFO allocation
  cannot fully satisfy an item; no payment or delivery record is created for these
  (consistent with "retain stockouts as operational events," but they are not retried).
- **Snapshot nature of "now":** the exported dataset is a snapshot taken at the end of
  the simulated window (2026-06-30). Any batch that would expire *during* the simulated
  period already shows `status: "expired"` in this export — this is why the "expiring
  inventory" query (`05_queries.js`, Q3) uses the dataset's own end date as its reference
  "now" rather than the real wall-clock date, and is documented inline in that script.
- **Reservation vs. physical stock:** `reserved_units` (held for accepted-but-undispatched
  orders) and `current_units` (physical, on-hand) are tracked separately on each batch;
  only receipt/dispatch/write-off/return_restock are written to `inventory_movements`,
  consistent with the brief's own list of movement-ledger events. See
  `docs/schema_design.md` for the full rationale.
- **One payment attempt per order:** a failed payment cancels the order rather than being
  retried; this keeps the lifecycle simple enough to defend in a viva (see the brief's
  "keep the work small enough... to defend").
- **Delivery retries:** up to one re-attempt after a failed delivery; a second failure is
  treated as permanently failed, the dispatched stock is returned to the batch
  (`return_restock`), and the captured payment is refunded in full.
