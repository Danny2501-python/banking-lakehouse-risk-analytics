# AWS rebuild

This reconstruction targets a fresh deployment in the selected AWS account.
The existing Rubber Ducking deployment uses separate cross-account access.
The new Gold schemas are versioned examples and are not drop-in replacements
for the existing QuickSight analysis.

1. Supply the Glue execution role ARN and a unique bucket name to Terraform under
   `infra/`. The role requires the Glue service trust, read access to Bronze and
   scripts, write access to derived output, catalog table creation in the two
   deployment databases, and CloudWatch logs. Review Terraform plan before apply.
2. Upload PRF_LN.csv and STG_LOAN_ATTRIBUTES.csv to the corresponding
   `bronze/prf_ln/` and `bronze/stg_loan_attributes/` prefixes.
3. Start the Glue job from the Terraform output and check the job run logs.
   The write mode is error-if-exists. After a failed or completed run, use a fresh
   output location and catalog for a new build.
4. Select the Terraform Athena workgroup, inspect the two Silver and six Gold
   tables, and reconcile Gold totals by snapshot and currency. Credit risk DPD
   thresholds are cumulative. The sample DPD SQL needs the deployed Gold database
   name in its FROM clause.
5. In QuickSight, use your existing subscription and create datasets from the
   six new Gold tables. Use their aggregation grain when building visuals.
   For cross-account placement, configure access to the new Glue catalog and
   S3 prefixes before creating the datasets. Refer to the project README for the
   deployed reference design.
6. For simulated forecasts, run the Python job documented in model/README.md.
   Use the uploaded model script as the SageMaker Processing entry point and
   direct output to a unique simulated S3 prefix. Connect the forecast and
   benchmark files to QuickSight using the SPICE field mapping documented there.

Open architecture-3d.html locally to explore the six pipeline stages.

## Deployment helpers

The `deploy/` scripts default to validation mode. With an authenticated AWS
session and boto3 installed, use `--execute` to submit a new SageMaker job or
create a new QuickSight analysis. The QuickSight config JSON supplies account,
region, template_id, optionally template_account, analysis_id, name, datasets
(a map from template placeholders to dataset IDs), and permissions (the
QuickSight API ResourcePermission array). Create the datasets and grant
template access before running the helper. The helper checks schemas and
creates an analysis whose ID is new. An existing analysis stays separate.
