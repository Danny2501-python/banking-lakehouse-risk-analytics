# Stockholm isolated test — 7 December 2026

- Terraform planned and applied nine isolated resources. Glue and SageMaker used separate scoped execution roles.
- One Glue 5.0 run, configured for 15 minutes with zero retries, reached the Bronze validation step and failed after 86 seconds. The standalone account number occurred twice for 66 keys. Both input tables had 500 unique account/customer pairs, and their key sets matched exactly. The corrected guard uses the pair for both inputs, matching the SQL join. The corrected job has not run on Glue.
- A local SQL reconciliation over the two synthetic Bronze inputs matched QuickSight Executive Overview on 500 loans, 17 overdue loans, VND 280,274,000,000 outstanding and PAR30 of 1.12% on 20 November 2026. The rebuild counts 500 distinct customer IDs, while the existing dashboard shows 434 customers. There are also 434 distinct account numbers in the Bronze fixture. This coincidence does not establish the existing mart's customer definition. Reconcile its lineage before changing either KPI.
- One SageMaker Processing run completed on a single `ml.t3.medium`, with `MaxRuntimeInSeconds=900`. The batch wrote the model, simulated transactions, backtest, metrics and seven-day forecast to the test S3 prefix. The forecast and metrics CSV checksums matched the reference artifacts. There was no persistent endpoint.

## Simulated forecast for 21–27 November 2026

- Disbursements: VND 36,831,062,666. MAE down 33.8%, RMSE down 37.1%.
- Principal collected: VND 25,861,890,023. MAE down 15.6%, RMSE down 22.7%.
- Interest collected: VND 2,419,518,011. MAE down 10.4%, RMSE down 14.1%.

The QuickSight forecast charts show the reference series. The isolated run's identical forecast and metrics artifacts were checked against that reference. The isolated Glue run did not produce Gold data for Athena or a fresh QuickSight ingestion.

## Glue rerun and QuickSight lineage

The rerun used the corrected script from `main` and a 15-minute timeout. It passed the Bronze key validation, then failed after 68 seconds when the Glue Data Catalog client tried to read the `default` database. The catalog returned no tables in the isolated Gold database after the run. Athena therefore had no rebuilt Gold tables to reconcile.

The Glue execution role needs `glue:GetDatabase` for `arn:aws:glue:<region>:<account>:database/default` and the corresponding catalog ancestor, in addition to its existing test Silver and Gold grants. This is a metadata read. It does not require writes to `default` or access to its tables. Check this permission before submitting another run.

The existing Executive Overview visual uses `SUM(total_customers)` from the SPICE dataset backed by `banking_gold.mart_lending_portfolio_daily` through Banking Athena Cross Account. QuickSight shows 434 from that mart. The rebuild counts distinct `CID` at snapshot and currency grain, yielding 500 on the local Bronze fixture. The same fixture has 434 distinct `ACN` values. The observed QuickSight definition establishes where the displayed value comes from. It does not establish how the upstream mart computed it. The test caller could not assume the cross-account source role, so the source mart's transformation remains unverified.

After a successful rebuild, run [the Athena validation queries](validate_gold.sql) with the deployed database names. The Data Quality mart may have zero rows when there are no exceptions.

## Rerun with default database metadata access

A separate inline policy on the Stockholm test Glue role granted only `glue:GetDatabase` for the region's `database/default` resource. The single authorized rerun had a 15-minute timeout and failed after 67 seconds, this time on `glue:CreateDatabase` against the catalog during Spark catalog initialization. No catalog write permission was added. This points to checking whether the account's `default` database exists and having it provisioned through the administrator's normal process if absent. The six-mart Athena reconciliation remains pending.

## Executive Overview layout

The eight KPIs are now in two equal-width rows. Portfolio size leads with Total Outstanding Balance, Total Loans, Total Customers, and Average Outstanding Per Loan. Credit risk follows with Overdue Loans, Overdue Loan Rate, Overdue Outstanding Balance, and Portfolio at Risk 30+ Days. The past-due charts and band table sit directly below, then the branch and segment charts. The saved layout was verified in Safari with VND selected. The displayed customer KPI remained 434 from the existing SPICE-backed mart.
