"""Prepare private, offline S3-only CloudFormation role candidates. No AWS calls."""

import argparse
import json
import re
from pathlib import Path

ROLE_NAME = "support-assistant-demo-artifact-executor"


def prepare(account: str, bucket: str, output: Path) -> dict:
    if not re.fullmatch(r"[0-9]{12}", account):
        raise ValueError("Expected a 12-digit AWS account ID")
    if not re.fullmatch(r"support-assistant-demo-[a-z0-9-]+", bucket) or len(bucket) > 63:
        raise ValueError("Use a reviewed support-assistant-demo- bucket name, at most 63 chars")
    if bucket.endswith("-"):
        raise ValueError("Bucket name must end with a letter or digit")
    root = Path(__file__).resolve().parents[1]
    private_root = root / "deployment-evidence"
    if private_root.resolve() != private_root:
        raise ValueError("deployment-evidence must not redirect through a symlink")
    output = output.resolve()
    if not output.is_relative_to(private_root) or output == private_root:
        raise ValueError("Output must be a new directory inside deployment-evidence")
    # Refuse existing paths and symlink escapes; generated account-specific files stay private.
    if not (root / ".gitignore").read_text().splitlines().count("deployment-evidence/"):
        raise ValueError("deployment-evidence/ must be Git-ignored")
    bucket_arn = f"arn:aws:s3:::{bucket}"
    role_arn = f"arn:aws:iam::{account}:role/{ROLE_NAME}"
    trust = {
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow", "Principal": {"Service": "cloudformation.amazonaws.com"},
            "Action": "sts:AssumeRole",
        }],
    }
    permissions = {
        "Version": "2012-10-17",
        "Statement": [{
            "Sid": "OneArtifactBucketOnly",
            "Effect": "Allow",
            "Action": [
                "s3:CreateBucket", "s3:DeleteBucket", "s3:ListBucket",
                "s3:GetBucket*", "s3:GetEncryptionConfiguration",
                "s3:GetLifecycleConfiguration", "s3:GetReplicationConfiguration",
                "s3:GetAccelerateConfiguration",
                "s3:PutBucketPublicAccessBlock", "s3:PutBucketOwnershipControls",
                "s3:PutEncryptionConfiguration", "s3:PutBucketTagging",
                "s3:PutBucketPolicy", "s3:DeleteBucketPolicy",
            ],
            "Resource": bucket_arn,
            "Condition": {"StringEquals": {"aws:RequestedRegion": "us-east-2"}},
        }],
    }
    pass_role = {
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow", "Action": "iam:PassRole", "Resource": role_arn,
            "Condition": {"StringEquals": {
                "iam:PassedToService": "cloudformation.amazonaws.com",
            }},
        }],
    }
    template = {
        "AWSTemplateFormatVersion": "2010-09-09",
        "Description": "One private artifact bucket; no application or model invocation.",
        "Resources": {
            "Artifacts": {"Type": "AWS::S3::Bucket", "Properties": {
                "BucketName": bucket,
                "PublicAccessBlockConfiguration": {
                    "BlockPublicAcls": True, "BlockPublicPolicy": True,
                    "IgnorePublicAcls": True, "RestrictPublicBuckets": True,
                },
                "OwnershipControls": {"Rules": [{"ObjectOwnership": "BucketOwnerEnforced"}]},
                "BucketEncryption": {"ServerSideEncryptionConfiguration": [{
                    "ServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"},
                }]},
            }},
            "ArtifactsPolicy": {"Type": "AWS::S3::BucketPolicy", "Properties": {
                "Bucket": {"Ref": "Artifacts"},
                "PolicyDocument": {"Version": "2012-10-17", "Statement": [{
                    "Effect": "Deny", "Principal": "*", "Action": "s3:*",
                    "Resource": [bucket_arn, f"{bucket_arn}/*"],
                    "Condition": {"Bool": {"aws:SecureTransport": "false"}},
                }]},
            }},
        },
        "Outputs": {"ArtifactBucketName": {"Value": {"Ref": "Artifacts"}}},
    }
    documents = {
        "trust.json": trust, "permissions.json": permissions,
        "pass-role-candidate.json": pass_role, "artifact-template.json": template,
        "plan.json": {
            "region": "us-east-2", "role_name": ROLE_NAME, "role_arn": role_arn,
            "bucket_name": bucket, "state": "offline_candidate_not_applied",
        },
    }
    output.mkdir(parents=True, exist_ok=False)
    for name, document in documents.items():
        with (output / name).open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(document, indent=2) + "\n")
    return documents


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-account", required=True)
    parser.add_argument("--bucket-name", required=True)
    parser.add_argument(
        "--output-dir", type=Path,
        default=Path(__file__).resolve().parents[1] / "deployment-evidence/cfn-artifact-role",
    )
    args = parser.parse_args()
    try:
        prepare(args.expected_account, args.bucket_name, args.output_dir)
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
    print("Prepared private offline candidates. No AWS role, permission or bucket was created.")


if __name__ == "__main__":
    main()
