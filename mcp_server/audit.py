"""Scripted MCP protocol scenarios. This is not an LLM tool-selection benchmark."""

import argparse
import asyncio
import hashlib
import json
import math
import platform
import statistics
import sys
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

from mcp import Client, StdioServerParameters

from support_assistant.contracts import load_corpus
from support_assistant.retrieval import build_bm25_index

ROOT = Path(__file__).resolve().parents[1]


async def audit(state_root: Path) -> dict:
    snapshot = state_root / "index-bm25.json"
    raw = (
        json.dumps(
            build_bm25_index(load_corpus(ROOT / "data/corpus.json")),
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    ).encode()
    snapshot.write_bytes(raw)
    index_sha = hashlib.sha256(raw).hexdigest()
    cases_raw = (ROOT / "data/evaluation.jsonl").read_bytes()
    cases = [json.loads(line) for line in cases_raw.decode().splitlines()]
    parameters = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "mcp_server",
            "--index",
            str(snapshot),
            "--index-sha256",
            index_sha,
            "--state-dir",
            str(state_root / "queue"),
        ],
        cwd=ROOT,
        env={"AWS_EC2_METADATA_DISABLED": "true"},
    )
    latencies = []
    traces = []
    async with Client(parameters, read_timeout_seconds=15) as client:
        tools = await client.list_tools()
        assert {tool.name for tool in tools.tools} == {
            "search_policies",
            "get_policy",
            "escalate_to_staff",
        }

        async def call(name: str, arguments: dict) -> dict:
            start = time.perf_counter()
            response = await client.call_tool(name, arguments)
            latencies.append((time.perf_counter() - start) * 1000)
            assert not response.is_error, response
            assert response.structured_content is not None
            return response.structured_content

        for case in cases:
            # Gold labels guide this explicitly scripted contract scenario, not the server.
            # The server receives only query or explicit tool arguments, never gold labels.
            trace = ["search_policies"]
            search = await call("search_policies", {"query": case["question"], "k": 5})
            ids = [hit["source_id"] for hit in search["hits"]]
            for source_id in ids:
                policy = await call("get_policy", {"source_id": source_id})
                assert policy["policy"]["id"] == source_id
                assert policy["policy"]["text"]
                trace.append("get_policy")
            escalated = case["category"] == "needs_review"
            if escalated:
                arguments = {
                    "request_id": case["id"],
                    "question": case["question"],
                    "reason": "requires_human_review",
                    "source_ids": ids,
                }
                preview = await call("escalate_to_staff", arguments)
                assert preview["status"] == "preview" and not preview["persisted"]
                queued = await call("escalate_to_staff", {**arguments, "commit": True})
                retry = await call("escalate_to_staff", {**arguments, "commit": True})
                assert queued["ticket_id"] == retry["ticket_id"]
                assert queued["status"] == "queued_locally" and not queued["staff_notified"]
                trace += ["escalate_to_staff"] * 3
            traces.append(
                {
                    "case_id": case["id"],
                    "split": case["split"],
                    "tool_sequence": trace,
                    "retrieved_ids": ids,
                    "gold_sources_retrieved": set(case["gold_source_ids"]) <= set(ids),
                    "scripted_escalation": escalated,
                }
            )
        for name, arguments in [
            ("search_policies", {"query": "returns", "k": 0}),
            ("get_policy", {"source_id": "../../.aws/credentials"}),
            ("get_policy", {"source_id": "UNKNOWN_ID"}),
            (
                "escalate_to_staff",
                {
                    "request_id": "../escape",
                    "question": "returns?",
                    "reason": "requires_human_review",
                    "source_ids": [],
                },
            ),
        ]:
            response = await client.call_tool(name, arguments)
            assert response.is_error, "Invalid tool arguments must return a protocol tool error"
    test_answerable = [
        row
        for row, case in zip(traces, cases, strict=True)
        if case["split"] == "test" and case["gold_source_ids"]
    ]
    times = sorted(latencies)
    return {
        "scope": "scripted_local_mcp_contract_scenarios_not_agent_tool_selection",
        "sdk": f"mcp=={version('mcp')}",
        "source_files_sha256": {
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted((ROOT / "mcp_server").glob("*.py"))
        },
        "python": platform.python_version(),
        "transport": "stdio",
        "model_invoked": False,
        "aws_requests": 0,
        "index_sha256": index_sha,
        "cases_sha256": hashlib.sha256(cases_raw).hexdigest(),
        "scenarios_passed": len(traces),
        "tool_calls_succeeded": len(times),
        "invalid_argument_checks_passed": 4,
        "scripted_review_scenarios": sum(t["scripted_escalation"] for t in traces),
        "test_all_gold_hit_at_5": {
            "numerator": sum(row["gold_sources_retrieved"] for row in test_answerable),
            "denominator": len(test_answerable),
        },
        "timing": {
            "scope": "local_client_tool_round_trip_excludes_process_startup_no_model",
            "p50_ms": round(statistics.median(times), 3),
            "p95_ms_nearest_rank": round(times[math.ceil(0.95 * len(times)) - 1], 3),
            "sample_size": len(times),
            "environment": platform.system(),
            "warning": "Single development-machine run, not a service latency benchmark",
        },
        "cases": traces,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; retain prior evidence and choose a fresh path")
    with tempfile.TemporaryDirectory(prefix="support-mcp-") as folder:
        result = asyncio.run(audit(Path(folder)))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "cases"}, indent=2))


if __name__ == "__main__":
    main()
