# Data quality evidence

Run the workflow in the [assignment README](../../README.md). The three databases
have different purposes. The evidence below comes from the saved MongoDB logs.

| Dataset | Evidence | Result |
|---|---|---|
| Raw synthetic staging | staging_data_quality_log.txt | 0 findings across 11 checks before cleaning |
| Clean synthetic data | clean_data_quality_log.txt | 0 findings across the same 11 checks after cleaning |
| Deliberately malformed fixture | test_fixture_data_quality_log_before.txt | 13 findings across 11 rules. Two invalid-stock checks overlap on one batch. |
| Treated fixture | test_fixture_data_quality_log_after_treatment.txt | 0 unhandled findings. Two orders remain flagged for manual review. |

The fixture is separate from the assignment dataset. Treatment is restricted to
the disposable fixture database. The wrong-store allocation on FXO903 and the
expired-batch allocation on FXO904 remain in the fixture and are listed for manual
review. The treatment run reports 11 initial findings because earlier rules
remove the invalid batch before later rules inspect it. The audit-only run
reports all 13 findings on the untouched fixture.

The cumulative refund fixture has two processed refunds of 4,000 paise each
against a captured payment of 5,600 paise. The treatment preserves the earlier
4,000-paise refund and adjusts the later refund to 1,600 paise, retaining its
original amount and recording a review flag. This demonstrates a correction to
synthetic records. Actual financial reconciliation would require source evidence.


## Cross-collection reference audit

The read-only `scripts/07_reference_integrity.js` records the number checked and
the number invalid for each relationship. A payment must belong to the same
order as the refund and have a BSON capture date. Historical captured payments
can have a refunded status. Refunded amounts are checked separately by the
quality script.

- [Staging reference audit](staging_reference_integrity.txt)
- [Clean reference audit](clean_reference_integrity.txt)
