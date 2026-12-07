"""Provision an analysis from a QuickSight template and existing datasets."""
import argparse
import json
from pathlib import Path

import boto3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text())
    account = cfg["account"]
    session = boto3.Session(region_name=cfg.get("region", "eu-north-1"))
    if session.client("sts").get_caller_identity()["Account"] != account:
        raise SystemExit("Unexpected AWS account.")
    client = session.client("quicksight")
    template = client.describe_template_definition(
        AwsAccountId=cfg.get("template_account", account),
        TemplateId=cfg["template_id"],
    )
    bindings = template["Definition"]["DataSetConfigurations"]
    if {item["Placeholder"] for item in bindings} != cfg["datasets"].keys():
        raise SystemExit("Dataset bindings must cover exactly the template placeholders.")
    references = []
    for binding in bindings:
        placeholder = binding["Placeholder"]
        dataset = client.describe_data_set(
            AwsAccountId=account, DataSetId=cfg["datasets"][placeholder]
        )["DataSet"]
        columns = {col["Name"]: col["Type"] for col in dataset["OutputColumns"]}
        for required in binding["DataSetSchema"].get("ColumnSchemaList", []):
            if columns.get(required["Name"]) != required["DataType"]:
                raise SystemExit(f"{placeholder}: incompatible column {required['Name']}")
        references.append(dict(DataSetPlaceholder=placeholder, DataSetArn=dataset["Arn"]))
    if not args.execute:
        print(f"Validated {len(references)} dataset bindings.")
        return
    result = client.create_analysis(
        AwsAccountId=account, AnalysisId=cfg["analysis_id"], Name=cfg["name"],
        SourceEntity=dict(SourceTemplate=dict(
            Arn=template["Arn"], DataSetReferences=references)),
        Permissions=cfg["permissions"],
    )
    print(result["Arn"], result["CreationStatus"])


if __name__ == "__main__":
    main()
