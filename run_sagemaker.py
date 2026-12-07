"""Start or inspect a bounded SageMaker Processing run."""
import argparse
from urllib.parse import urlparse

import boto3
from botocore.exceptions import ClientError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("account", "job", "role", "image", "input", "output"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--region", default="eu-north-1")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    session = boto3.Session(region_name=args.region)
    if session.client("sts").get_caller_identity()["Account"] != args.account:
        raise SystemExit("Unexpected AWS account.")
    source, target = map(urlparse, (args.input, args.output))
    if (source.scheme != "s3" or target.scheme != "s3" or not source.path.endswith(".py")
            or not target.path.startswith("/simulated/")):
        raise SystemExit("Use an S3 Python input and a dedicated simulated output prefix.")
    config = dict(
        ProcessingJobName=args.job, RoleArn=args.role,
        AppSpecification=dict(ImageUri=args.image, ContainerEntrypoint=[
            "python3", "/opt/ml/processing/input/" + source.path.rsplit("/", 1)[-1],
            "/opt/ml/processing/output",
        ]),
        ProcessingResources=dict(ClusterConfig=dict(
            InstanceCount=1, InstanceType="ml.t3.medium", VolumeSizeInGB=10)),
        StoppingCondition=dict(MaxRuntimeInSeconds=900),
        NetworkConfig=dict(EnableNetworkIsolation=True),
        ProcessingInputs=[dict(InputName="source", S3Input=dict(
            S3Uri=args.input, LocalPath="/opt/ml/processing/input",
            S3DataType="S3Prefix", S3InputMode="File"))],
        ProcessingOutputConfig=dict(Outputs=[dict(OutputName="forecast", S3Output=dict(
            S3Uri=args.output, LocalPath="/opt/ml/processing/output",
            S3UploadMode="EndOfJob"))]),
    )
    client = session.client("sagemaker")
    try:
        job = client.describe_processing_job(ProcessingJobName=args.job)
    except ClientError as error:
        if error.response["Error"]["Code"] not in {"ResourceNotFound", "ValidationException"}:
            raise
        if error.response["Error"]["Code"] == "ValidationException" and (
            "Could not find requested job" not in error.response["Error"]["Message"]
        ):
            raise
        if not args.execute:
            print("Dry run. One ml.t3.medium instance, 900 seconds maximum.")
            return
        print(client.create_processing_job(**config)["ProcessingJobArn"])
        return
    print(job["ProcessingJobStatus"], job.get("FailureReason", ""))
    if job["ProcessingJobStatus"] == "Completed":
        s3 = session.client("s3")
        for name in ("simulated_transactions.csv", "model.json", "forecast_metrics.csv",
                     "backtest_7day.csv", "forecast_next_7_days.csv"):
            result = s3.head_object(Bucket=target.netloc,
                                    Key=f"{target.path.strip('/')}/{name}")
            print(name, result["ContentLength"])


if __name__ == "__main__":
    main()
