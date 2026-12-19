# CFPB report figures

- `01_complaint_issues.png` shows the five largest issue categories. Its denominator is all 89,978 complaints.
- `02_company_untimely_rates.png` shows the five highest untimely rates among companies with at least 250 known responses. Labels include the numerator and denominator. The dashed line shows the rate across the full cohort.

Both figures use the [independently reconciled DuckDB results](../reference_results.json), which match the [MongoDB output](../mongodb_results.json). The full MongoDB pipelines are in [queries/analyse.js](../../queries/analyse.js).
