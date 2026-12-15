"""Render private CloudFormation review files for the disabled BM25 demo, offline."""

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from types import SimpleNamespace

from samtranslator.translator.transform import transform
from samtranslator.yaml_helper import yaml_parse

ROOT = Path(__file__).resolve().parents[1]
STACK = "support-assistant-demo"
REGION = "us-east-2"


def render(account: str, packaged: Path, snapshot: Path) -> dict:
    if not re.fullmatch(r"[0-9]{12}", account):
        raise ValueError("Expected a 12-digit project account")
    raw = snapshot.read_bytes()
    index = json.loads(raw)
    if index["retrieval_mode"] != "bm25" or len(index["documents"]) != 20:
        raise ValueError("Expected the 20-section BM25 snapshot")
    params = {
        "ConcurrencyMode": "account-pool",
        "RetrievalMode": "bm25",
        "ModelCallsEnabled": "false",
        "GenerationModelId": "amazon.nova-lite-v1:0",
        "IndexSha256": hashlib.sha256(raw).hexdigest(),
    }
    source = yaml_parse(packaged.read_text(encoding="utf-8"))
    prefix = f"s3://{STACK}-artifacts-{account}-{REGION}/{STACK}/"
    if not source["Resources"]["SupportFunction"]["Properties"]["CodeUri"].startswith(prefix):
        raise ValueError("Unexpected artifact location")
    # Supply SAM's lookup locally. Remove its generated role before emitting either template.
    lookup = SimpleNamespace(
        load=lambda: {
            "AWSLambdaBasicExecutionRole": (
                "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
            )
        }
    )
    full = transform(source, params, lookup)
    resources = full["Resources"]
    resources.pop("SupportFunctionRole")
    fn = f"{STACK}-ask"
    props = resources["SupportFunction"]["Properties"]
    props.update(
        Role=f"arn:aws:iam::{account}:role/{STACK}-runtime",
        FunctionName=fn,
        Description="IAM-authenticated business support demo",
    )
    resources["IndexBucket"]["Properties"]["BucketName"] = f"{STACK}-index-{account}-{REGION}"
    api = resources["SupportApi"]
    paths = api["Properties"]["Body"]["paths"]
    if set(paths) != {"/ask"} or set(paths["/ask"]) != {"post"}:
        raise ValueError("Unexpected routes")
    post = paths["/ask"]["post"]
    if post["security"] != [{"AWS_IAM": []}]:
        raise ValueError("IAM authentication required")
    # A fixed function ARN lets the API exist before the stage or Lambda permission.
    post["x-amazon-apigateway-integration"]["uri"] = (
        f"arn:aws:apigateway:{REGION}:lambda:path/2015-03-31/functions/"
        f"arn:aws:lambda:{REGION}:{account}:function:{fn}/invocations"
    )
    output = {"ApiId": {"Value": {"Ref": "SupportApi"}}}
    full["Outputs"].update(output)
    full["Outputs"]["ModelCallsEnabled"] = {"Value": {"Ref": "ModelCallsEnabled"}}
    stage = resources.pop("SupportApiApiGatewayDefaultStage")["Properties"]
    stage.pop("Tags", None)
    stage.pop("ApiId")
    stage["Description"] = "IAM-protected support demo"
    bootstrap = {"Resources": {"SupportApi": api}, "Outputs": output}
    return {"bootstrap": bootstrap, "full": full, "params": params, "stage": stage}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account", required=True)
    parser.add_argument("--packaged", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, default=ROOT / "artifacts/index-bm25.json")
    args = parser.parse_args()
    os.environ["AWS_DEFAULT_REGION"] = REGION
    os.environ["AWS_EC2_METADATA_DISABLED"] = "true"
    files = render(args.account, args.packaged, args.snapshot)
    private = ROOT / "deployment-evidence"
    dest = private / "disabled-review"
    if private.resolve() != private or "deployment-evidence/" not in (
        ROOT / ".gitignore"
    ).read_text().splitlines():
        raise ValueError("Expected a private Git-ignored evidence directory")
    dest.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        with (dest / f"{name}.json").open("x", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)


if __name__ == "__main__":
    main()
