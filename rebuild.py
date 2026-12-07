"""Glue Spark entry point for a fresh Bronze-to-Gold rebuild."""
import sys
from urllib.parse import urlsplit

import boto3
from awsglue.context import GlueContext
from awsglue.job import Job
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext

OPTIONS = ["JOB_NAME", "BRONZE_URI", "OUTPUT_URI", "SQL_URI", "DATABASE"]
args = getResolvedOptions(sys.argv, OPTIONS)
context = GlueContext(SparkContext.getOrCreate())
spark = context.spark_session
job = Job(context)
job.init(args["JOB_NAME"], args)

for source in ("prf_ln", "stg_loan_attributes"):
    path = args["BRONZE_URI"].rstrip("/") + "/" + source + "/"
    frame = spark.read.option("header", True).option("mode", "FAILFAST").csv(path)
    if frame.where("ACN is null OR CID is null").limit(1).count():
        raise ValueError(f"Missing loan/customer key in {source}")
    # The SQL join uses the account/customer pair. ACN can recur across customers.
    if frame.groupBy("ACN", "CID").count().where("count > 1").limit(1).count():
        raise ValueError(f"Duplicate (ACN, CID) source key in {source}")
    frame.createOrReplaceTempView(source)

sql_uri = urlsplit(args["SQL_URI"])
sql = boto3.client("s3").get_object(
    Bucket=sql_uri.netloc, Key=sql_uri.path.lstrip("/")
)["Body"].read().decode("utf-8")
for statement in sql.split(";"):
    if statement.strip():
        spark.sql(statement)

tables = {
    "silver": ("dim_loan_account", "dq_loan_exceptions"),
    "gold": (
        "mart_lending_portfolio_daily", "mart_credit_risk_daily",
        "mart_branch_performance_daily", "mart_customer_segment_daily",
        "mart_customer_concentration_daily", "mart_data_quality_daily",
    ),
}
if not args["DATABASE"].replace("_", "").isalnum():
    raise ValueError("Invalid database name")
for layer, names in tables.items():
    database = f'{args["DATABASE"]}_{layer}'
    for name in names:
        path = f'{args["OUTPUT_URI"].rstrip("/")}/{layer}/{name}/'
        spark.table(name).write.format("parquet").mode("errorifexists").option(
            "path", path
        ).saveAsTable(f"{database}.{name}")
job.commit()
