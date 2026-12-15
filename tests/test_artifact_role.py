"""Scope and privacy checks for the offline execution-role candidate builder."""

import importlib.util
import json
import sys

import pytest

SPEC = importlib.util.spec_from_file_location("artifact_role", "scripts/prepare-artifact-role.py")
helper = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(helper)


@pytest.fixture
def private_output(tmp_path, monkeypatch):
    (tmp_path / "scripts").mkdir()
    (tmp_path / ".gitignore").write_text("deployment-evidence/\n")
    monkeypatch.setattr(helper, "__file__", str(tmp_path / "scripts/prepare-artifact-role.py"))
    return tmp_path / "deployment-evidence/role"


def test_role_cannot_manage_other_buckets_objects_roles_or_models(private_output):
    docs = helper.prepare("123456789012", "support-assistant-demo-artifacts-test", private_output)
    statement = docs["permissions.json"]["Statement"][0]
    assert statement["Resource"] == "arn:aws:s3:::support-assistant-demo-artifacts-test"
    assert all(action.startswith("s3:") for action in statement["Action"])
    assert not any("Object" in action for action in statement["Action"])
    assert statement["Condition"]["StringEquals"]["aws:RequestedRegion"] == "us-east-2"
    assert docs["trust.json"]["Statement"][0]["Principal"] == {
        "Service": "cloudformation.amazonaws.com"
    }
    pass_role = docs["pass-role-candidate.json"]["Statement"][0]
    assert pass_role["Resource"] == (
        "arn:aws:iam::123456789012:role/support-assistant-demo-artifact-executor"
    )
    assert pass_role["Condition"]["StringEquals"] == {
        "iam:PassedToService": "cloudformation.amazonaws.com"
    }
    template = docs["artifact-template.json"]
    assert {item["Type"] for item in template["Resources"].values()} == {
        "AWS::S3::Bucket", "AWS::S3::BucketPolicy"
    }
    bucket = template["Resources"]["Artifacts"]["Properties"]
    assert all(bucket["PublicAccessBlockConfiguration"].values())
    assert "AES256" in json.dumps(bucket)
    assert "aws:SecureTransport" in json.dumps(template)
    assert len(list(private_output.iterdir())) == 5
    with pytest.raises(FileExistsError):
        helper.prepare("123456789012", "support-assistant-demo-artifacts-test", private_output)


@pytest.mark.parametrize("account,bucket", [
    ("123", "support-assistant-demo-test"),
    ("123456789012", "unrelated-bucket"),
    ("123456789012", "support-assistant-demo-*"),
    ("123456789012", "support-assistant-demo-test-"),
])
def test_invalid_scope_is_rejected_before_writing(private_output, account, bucket):
    with pytest.raises(ValueError):
        helper.prepare(account, bucket, private_output)
    assert not private_output.exists()


def test_public_output_or_symlink_escape_rejected(private_output):
    root = private_output.parents[1]
    outside = root / "public-output"
    with pytest.raises(ValueError):
        helper.prepare("123456789012", "support-assistant-demo-test", outside)
    private_output.parent.mkdir()
    try:
        private_output.symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        if sys.platform != "win32" or exc.winerror != 1314:
            raise
        # Exercise a real directory redirect without Windows symlink privileges.
        import _winapi

        outside.mkdir()
        _winapi.CreateJunction(str(outside), str(private_output))
        private_output = private_output / "candidate"
        outside = outside / "candidate"
        assert private_output.resolve() == outside.resolve()
    with pytest.raises(ValueError):
        helper.prepare("123456789012", "support-assistant-demo-test", private_output)
    assert not outside.exists()
