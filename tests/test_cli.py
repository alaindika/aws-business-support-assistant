import json
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest

from support_assistant import cli
from support_assistant.cli import main, signed_request


@pytest.mark.parametrize("command", ["evaluate-retrieval", "demo", "review-sheet"])
def test_offline_commands(monkeypatch, tmp_path, command):
    path = tmp_path / ("review.csv" if command == "review-sheet" else "report.json")
    monkeypatch.setattr("sys.argv", ["support-assistant", command, "--output", str(path)])
    main()
    assert path.exists()
    if command == "demo":
        assert json.loads(path.read_text())["mode"] == "offline_source_browser_not_ai_answers"


@pytest.mark.parametrize("command", ["build-index", "evaluate-live"])
def test_live_commands_blocked_without_flag(monkeypatch, command):
    argv = ["support-assistant", command]
    if command == "evaluate-live":
        argv += ["--endpoint", "https://example.com/ask"]
    monkeypatch.setattr("sys.argv", argv)
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2


def test_signed_request_rejects_non_gateway_destinations():
    for endpoint in [
        "http://example.com",
        "https://example.com/ask",
        "https://user:password@id.execute-api.us-east-1.amazonaws.com/ask",
    ]:
        with pytest.raises(ValueError):
            signed_request(endpoint, {"question": "returns?"}, "us-east-1")


def test_signed_request_adds_signature_without_network(monkeypatch):
    import boto3
    from botocore.credentials import Credentials

    credentials = Credentials("testing", "testing", "test-token")
    monkeypatch.setattr(
        boto3, "Session", lambda: SimpleNamespace(get_credentials=lambda: credentials)
    )

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, size):
            return b'{"status":"needs_review"}'

    class Opener:
        def open(self, request, timeout):
            assert request.get_header("Authorization").startswith("AWS4-HMAC-SHA256")
            assert json.loads(request.data) == {"question": "returns?"}
            assert timeout == 35
            return Response()

    monkeypatch.setattr(cli, "build_opener", lambda *args: Opener())
    result = signed_request(
        "https://test.execute-api.us-east-1.amazonaws.com/ask",
        {"question": "returns?"},
        "us-east-1",
    )
    assert result["status"] == "needs_review"


def test_redirects_not_followed():
    assert cli.NoRedirect().redirect_request(None, None, 302, "", {}, "https://elsewhere") is None


def test_live_recording_uses_one_run_id_and_keeps_metadata(monkeypatch, tmp_path):
    output = tmp_path / "live.jsonl"
    monkeypatch.setattr(cli, "signed_request", lambda *args: {"status": "needs_review"})
    monkeypatch.setattr(
        "sys.argv",
        [
            "support-assistant",
            "evaluate-live",
            "--allow-aws",
            "--endpoint",
            "https://test.execute-api.us-east-1.amazonaws.com/ask",
            "--repeats",
            "2",
            "--output",
            str(output),
        ],
    )
    main()
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert len(rows) == 58
    assert len({r["run_id"] for r in rows}) == 1
    assert len({r["case_id"] for r in rows}) == 29
    assert all(len(r["system_prompt_sha256"]) == 64 for r in rows)
    with pytest.raises(FileExistsError):
        main()


@pytest.mark.parametrize(
    "error,count",
    [
        (HTTPError("url", 403, "Forbidden", {}, None), 1),
        (HTTPError("url", 503, "Unavailable", {}, None), 29),
        (OSError("failed"), 1),
    ],
)
def test_live_failures_are_recorded_without_raw_error_text(monkeypatch, tmp_path, error, count):
    output = tmp_path / "live.jsonl"

    def fail(*args):
        raise error

    monkeypatch.setattr(cli, "signed_request", fail)
    monkeypatch.setattr(
        "sys.argv",
        [
            "support-assistant",
            "evaluate-live",
            "--allow-aws",
            "--endpoint",
            "https://test.execute-api.us-east-1.amazonaws.com/ask",
            "--output",
            str(output),
        ],
    )
    main()
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert len(rows) == count
    assert all("error" in row and "response" not in row for row in rows)
    assert "failed" not in output.read_text()


def test_build_index_checks_output_before_making_calls(monkeypatch, tmp_path):
    output = tmp_path / "existing.json"
    output.write_text("keep me")
    monkeypatch.setattr(
        "sys.argv", ["support-assistant", "build-index", "--allow-aws", "--output", str(output)]
    )
    with pytest.raises(SystemExit):
        main()
    assert output.read_text() == "keep me"
