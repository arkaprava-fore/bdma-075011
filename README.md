# Big Data Management & Analytics

**Arkaprava Dey · 075011 · Section K · FORE School of Management**

| Individual assignment | Business question | Evidence |
| --- | --- | --- |
| [1 · Dark Batch](assignment1/) | Can six dark stores reconcile batch inventory and identify orders at risk? | [Report](assignment1/075011_ArkapravaDey_Assignment1_Research_Report.pdf) · [Validation logs](assignment1/results/quality_logs/) · [Query outputs](assignment1/results/query_outputs/) |
| [2 · CFPB credit card complaints](assignment2/) | Which issues and response delays deserve review across 89,978 complaints in 2025? | [Report](assignment2/075011_ArkapravaDey_Assignment2_Report.pdf) · [Charts](assignment2/results/charts/) · [MongoDB evidence](assignment2/results/screenshots/) |

## Reproduce the analyses

The [Dark Batch guide](assignment1/README.md) covers synthetic data generation, schema design, cleaning and stock reconciliation. The [CFPB guide](assignment2/README.md) documents the public data source, MongoDB aggregations, ranking thresholds and independent DuckDB checks. Each guide includes run instructions, limitations and AI disclosures.


## Local verification · 20 December 2026

[Verification guide](verification/) · [Dark Batch captures](assignment1/results/screenshots/) · [Dark Batch output](verification/dark-batch.txt) · [CFPB output](verification/cfpb.txt)

Both local runs passed. The stock ledger matched the 18 units remaining in batch B001. MongoDB reconciled all 89,978 complaints against the CFPB source. The guide explains how the output images were produced and how to repeat each check.
