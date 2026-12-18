# Dark Batch — BDMA Assignment 1

An original MongoDB database for a **fictional** quick-commerce ("q-commerce") operator
running dark stores in Delhi NCR (Jan–Jun 2026). Covers inventory replenishment, batch
expiry (FEFO), order fulfilment and dispatch. All data is synthetic.

AI disclosure: this assignment (schema design, the Python data generator, the MongoDB
cleaning/validation/query scripts, and this documentation) was built with the assistance
of an AI coding assistant (Claude), working from a written project brief; the assistant
designed the schema and built and tested the initial implementation. ChatGPT Codex
audited and revised the checks and reran the MongoDB workflow.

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
│   └── 06_batch_trace.js          the advanced demo: batch B001 / order O0001 trace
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

# 4. Build the clean, analysis-ready database (validators + indexes)
mongosh scripts/03_clean_and_build.js

# 5. Run data quality checks against the clean database (expect 0 issues on every rule)
mongosh "mongodb://127.0.0.1:27017/dark_batch" scripts/04_data_quality_checks.js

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

## Known assumptions / limitations (recorded per the brief's "Instruction to the receiving AI")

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
