from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from samtranslator.translator.transform import transform
from samtranslator.yaml_helper import yaml_parse


def test_template_has_auth_scoped_resources_and_disabled_live_calls():
    template = yaml_parse(Path("template.yaml").read_text())
    resources = template["Resources"]
    auth = resources["SupportApi"]["Properties"]["Auth"]
    assert auth == {"EnableIamAuthorizer": True, "DefaultAuthorizer": "AWS_IAM"}
    assert template["Parameters"]["ModelCallsEnabled"]["Default"] == "false"
    function = resources["SupportFunction"]["Properties"]
    assert template["Parameters"]["ConcurrencyMode"]["Default"] == "reserved"
    assert function["ReservedConcurrentExecutions"] == {
        "Fn::If": ["ReserveOneExecution", 1, {"Ref": "AWS::NoValue"}]
    }
    assert function["Timeout"] < 30
    statements = function["Policies"][0]["Statement"]
    assert statements[0]["Action"] == "s3:GetObject"
    assert statements[1]["Action"] == "bedrock:InvokeModel"
    embedding_permission = statements[1]["Resource"][1]
    assert embedding_permission["Fn::If"][0] == "UseDenseRetrieval"
    assert embedding_permission["Fn::If"][2] == {"Ref": "AWS::NoValue"}
    assert "*" not in str(statements)
    blocks = resources["IndexBucket"]["Properties"]["PublicAccessBlockConfiguration"]
    assert all(blocks.values())


def test_sam_transform_preserves_auth_and_explicit_concurrency_choice():
    template = yaml_parse(Path("template.yaml").read_text())
    template["Resources"]["SupportFunction"]["Properties"]["CodeUri"] = (
        "s3://fictional-build-bucket/function.zip"
    )
    translated = transform(
        deepcopy(template),
        {"ConcurrencyMode": "account-pool", "RetrievalMode": "bm25", "IndexSha256": "a" * 64},
        SimpleNamespace(
            load=lambda: {
                "AWSLambdaBasicExecutionRole": (
                    "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
                )
            }
        ),
    )
    function = translated["Resources"]["SupportFunction"]["Properties"]
    assert translated["Conditions"]["ReserveOneExecution"] == {
        "Fn::Equals": [{"Ref": "ConcurrencyMode"}, "reserved"]
    }
    assert function["ReservedConcurrentExecutions"] == {
        "Fn::If": ["ReserveOneExecution", 1, {"Ref": "AWS::NoValue"}]
    }
    assert function["Environment"]["Variables"]["MODEL_CALLS_ENABLED"] == {
        "Ref": "ModelCallsEnabled"
    }
    assert "ProvisionedConcurrencyConfig" not in function
    assert function["Environment"]["Variables"]["RETRIEVAL_MODE"] == {"Ref": "RetrievalMode"}
    policy = translated["Resources"]["SupportFunctionRole"]["Properties"]["Policies"][0]
    embedding_permission = policy["PolicyDocument"]["Statement"][1]["Resource"][1]
    assert embedding_permission["Fn::If"][0] == "UseDenseRetrieval"
    assert embedding_permission["Fn::If"][2] == {"Ref": "AWS::NoValue"}
    api = translated["Resources"]["SupportApi"]["Properties"]["Body"]
    assert api["paths"]["/ask"]["post"]["security"] == [{"AWS_IAM": []}]
