# Local MongoDB verification · 20 December 2026

Both assignments ran in separate disposable MongoDB instances on Windows. The text files preserve the command output for review alongside the figures.

## Assignment 1 · Dark Batch

[Read the output](dark-batch.txt) · [Inspect the queries](../assignment1/scripts/05_queries.js) · [View the four captures](../assignment1/results/screenshots/)

The output combines five logs in execution order. Each section starts with its original filename. The four images show selected mongosh results in a custom Windows viewer.

| Check | Result |
| --- | --- |
| Clean collections | All 11 quality checks reported zero issues. All seven reference checks passed. |
| Deliberately malformed test data | The checks found 11 issues. Two orders remain flagged for manual review in the separate test database. |
| Expiry exposure (Q3) | Six stores had 2,150 units due to expire within ten days. DS003, DS005 and DS006 tied at 360 units each, so their display order can vary. |
| Order and product link (Q5) | Order O0001 includes two units of Toned Milk 500 ml, worth 5,600 paise in total. |
| Stock reconciliation | Batch B001 received 20 units and issued two. The ledger and stored balance both show 18 units. |

## Assignment 2 · CFPB

[Read the output](cfpb.txt) · [Inspect the pipelines](../assignment2/queries/analyse.js) · [Check the complete results](../assignment2/results/mongodb_results.json) · [View transcript excerpts](../assignment2/results/screenshots/)

MongoDB verified all 89,978 complaints against the source. The freshly generated results matched the saved JSON after parsing. The three images in the evidence folder display excerpts from the saved transcript.

- **Product review.** Statement purchase problems accounted for 19,810 complaints (22.02%). Review the dispute process for this category first.
- **Response review.** Block had the highest late rate among companies with at least 250 known responses (42 of 530, or 7.92%). American Express had the largest late count (51 of 4,714). These measures answer different operational questions.

## Reproduce the checks

From the repository root on Windows, install the prerequisites in the [Dark Batch guide](../assignment1/) and [CFPB guide](../assignment2/). Run each command in PowerShell. The scripts regenerate local result files.

```powershell
powershell -NoProfile -File .\assignment1\run_all.ps1
powershell -NoProfile -File .\assignment2\run-local.ps1
```
