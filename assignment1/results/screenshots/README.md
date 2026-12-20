# Dark Batch | MongoDB output screenshots

These images capture standard output directly from mongosh in a custom read-only Windows viewer during the 20 December 2026 local run. The viewer records the script, output line range and capture time. The database ran in an isolated MongoDB instance with seed 42. The complete run passed its quality and stock reconciliation checks.

| Screenshot | Supporting evidence |
| --- | --- |
| [Reference audit](01_reference_check.png) | [Seven checks](../quality_logs/clean_reference_integrity.txt) found no broken references, including 6,174 inventory movements. |
| [Insertion and filtering](02_insert_and_filter.png) | [Q1 and Q2](../query_outputs/05_queries_output.txt) show the insertion acknowledgement and five active dairy products sorted by price. |
| [Expiry by store](03_expiry_query.png) | [Q3](../query_outputs/05_queries_output.txt) groups active units by store over the ten-day expiry window. |
| [Batch reconciliation](04_batch_trace.png) | [B001](../query_outputs/06_batch_trace_output.txt) has 18 units left after dispatching two to order O0001. |

