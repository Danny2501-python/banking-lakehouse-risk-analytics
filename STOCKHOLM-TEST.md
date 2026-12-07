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
