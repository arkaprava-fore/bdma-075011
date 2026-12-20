# Dark Batch | MongoDB output screenshots

These screenshots show the saved mongosh outputs from the verified local run in a read-only log viewer. Each image identifies its source file and line range. The original text files contain the complete results.

| Screenshot | Supporting evidence |
| --- | --- |
| [Reference audit](01_reference_check.png) | [Seven checks](../quality_logs/clean_reference_integrity.txt) found no broken references, including 6,174 inventory movements. |
| [Insertion and filtering](02_insert_and_filter.png) | [Q1 and Q2](../query_outputs/05_queries_output.txt) show the insertion acknowledgement and five active dairy products sorted by price. |
| [Expiry by store](03_expiry_query.png) | [Q3](../query_outputs/05_queries_output.txt) groups active units by store over the ten-day expiry window. |
| [Batch reconciliation](04_batch_trace.png) | [B001](../query_outputs/06_batch_trace_output.txt) has 18 units left after dispatching two to order O0001. |
