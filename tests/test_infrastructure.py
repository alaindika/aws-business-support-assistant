from pathlib import Path

from samtranslator.yaml_helper import yaml_parse


def test_template_has_auth_scoped_resources_and_disabled_live_calls():
    template = yaml_parse(Path("template.yaml").read_text())
    resources = template["Resources"]
    auth = resources["SupportApi"]["Properties"]["Auth"]
    assert auth == {"EnableIamAuthorizer": True, "DefaultAuthorizer": "AWS_IAM"}
    assert template["Parameters"]["ModelCallsEnabled"]["Default"] == "false"
    function = resources["SupportFunction"]["Properties"]
    assert function["ReservedConcurrentExecutions"] == 1
    assert function["Timeout"] < 30
    statements = function["Policies"][0]["Statement"]
    assert statements[0]["Action"] == "s3:GetObject"
    assert statements[1]["Action"] == "bedrock:InvokeModel"
    assert "*" not in str(statements)
    blocks = resources["IndexBucket"]["Properties"]["PublicAccessBlockConfiguration"]
    assert all(blocks.values())
