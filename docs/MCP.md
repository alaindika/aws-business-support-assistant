# Local policy tools over MCP

A bounded, locally running extension to the fictional Northline support assistant. The
server uses the official MCP Python SDK 2.3.0 and stdio transport. There is no HTTP listener,
LLM provider, AWS request, agent loop, Claude integration or external staff notification.
The optional dependencies and root-level module are separate from the Lambda package.

## Tools and boundaries

| Tool | Inputs and behavior | Side effects |
| --- | --- | --- |
| search_policies | Bounded query, k=1..5; BM25 hits with IDs, versions, previews and ranking scores | None; does not decide answerability |
| get_policy | One known policy ID; returns full fictional policy text and the pinned index digest | None; no file paths or URLs accepted |
| escalate_to_staff | Bounded request ID, question, reason, known source IDs; preview by default | commit=true queues a local SQLite record; never emails staff or changes an enterprise system |

The index must match the exact operator-supplied SHA256 and pass the existing BM25 schema
and corpus-digest checks. Source text and questions are untrusted data. A matching passage
or exact quote does not certify semantic support. The server does not infer an escalation
reason, choose tools autonomously, or resolve policy contradictions.

The queue rejects duplicate request IDs with changed content. Identical retries return the
same receipt without duplicate rows, including concurrent retries. It holds at most 1,000
records. Its default path is `artifacts/mcp-local/escalations.sqlite3`, which is Git-ignored.
A receipt explicitly says `staff_notified=false`. The commit flag is an explicit client
instruction, not proof that a human approved a ticket. Tool annotations are host hints,
not authorization. Access is inherited from the local process running the stdio server.

The local queue stores question text. Use only the fictional demonstration cases. It is
not a production ticketing service, tenant boundary or enterprise access-control system.
Operator-selected state directories require normal filesystem protections; permission-bit
behavior differs between Windows and Unix. Review or remove local demo records when finished.

## Reproduce without an AWS account

Use Python 3.12 in an isolated environment from the repository root. These commands do not
modify the AWS deployment environment:

```powershell
uv venv --python 3.12 --seed build-tools/mcp
.\build-tools\mcp\Scripts\python.exe -m pip install -r requirements-mcp.txt
.\build-tools\mcp\Scripts\python.exe -m pip install --no-deps -e .
.\build-tools\mcp\Scripts\python.exe -m support_assistant build-index --retrieval-mode bm25 --output artifacts/index-mcp.json
```

In Bash, use `python3.12 -m venv build-tools/mcp`, then `build-tools/mcp/bin/python` for the
same commands. Keep the prepared deployment `.venv` and isolated SAM installation intact.
The existing builder refuses to overwrite a snapshot. Verify an existing file or choose a
fresh path instead of deleting deployment evidence. The current source produces SHA256:

```
c0b59fa61164859d13cfa040ddcd697ca56f527648c3d429359487527da5d0d4
```

Start the server from the repository root:

```powershell
.\build-tools\mcp\Scripts\python.exe -m mcp_server --index artifacts/index-mcp.json --index-sha256 c0b59fa61164859d13cfa040ddcd697ca56f527648c3d429359487527da5d0d4
```

This waits for an MCP client. Stdout carries protocol messages only. Per-tool timing and
success events go to stderr without question text. Third-party client/SDK diagnostics can
still contain supplied arguments, so inspect raw diagnostic files before sharing them.

## Protocol scenarios and timing

```powershell
.\build-tools\mcp\Scripts\python.exe -m pytest -q mcp_tests
.\build-tools\mcp\Scripts\python.exe -m mcp_server.audit --output artifacts/mcp-audit.json
```

The audit starts a real server subprocess using the official SDK client. All 37 existing
cases exercise search and reads. Eight review-labelled cases additionally preview, commit
and retry local escalation. The client uses existing gold labels to prescribe these
sequences. **This tests tool contracts and workflow execution, not model-selected tool
routing, escalation accuracy or resistance to model prompt injection.** Gold labels are not
passed to the server. Four invalid-input calls must return tool errors.

The known retrieval miss remains: 22/23 answerable test cases retrieve all required sources
in the top five. The audit neither edits cases nor claims the tools fix that failure.
Local client round-trip timing includes SDK/IPC and tool execution but excludes process
startup. Server timings cover only individual tool work. Neither measures model inference,
cloud API latency, throughput, operational cost or production performance. No token counts
are fabricated: the extension invokes no model and reports `model_invoked=false`.

`results/mcp_contract_summary.json` records one actual development-machine run. Timings can
vary and are not CI thresholds. The published summary omits machine paths and queue records.
The core 105-test suite and optional MCP suite are reported separately; core application
coverage does not measure the MCP extension.

## MCP Inspector

The free Inspector CLI 2.19.0 was actually used to list all three tools and call `get_policy`.
With a supported Node.js version, use the optional isolated Python executable below:

```powershell
npx --yes @modelcontextprotocol/inspector@2.19.0 --cli .\build-tools\mcp\Scripts\python.exe -m mcp_server --index artifacts/index-mcp.json --index-sha256 c0b59fa61164859d13cfa040ddcd697ca56f527648c3d429359487527da5d0d4 --method tools/list
npx --yes @modelcontextprotocol/inspector@2.19.0 --cli .\build-tools\mcp\Scripts\python.exe -m mcp_server --index artifacts/index-mcp.json --index-sha256 c0b59fa61164859d13cfa040ddcd697ca56f527648c3d429359487527da5d0d4 --method tools/call --tool-name get_policy --tool-arg source_id=CUSTOM_RETURNS
```

No graphical Inspector interaction or Claude-host connection is claimed. A host can later
connect to the same stdio command, but a client connection alone is not an autonomous agent.

## Interview and résumé scope

Defensible: "Built a local stdio MCP server for BM25 policy search, policy lookup and an
idempotent SQLite review queue; validated all 37 scripted protocol scenarios and logged
local tool timings."

Not established: Claude project experience, model-selected tools, autonomous agents,
AgentCore, live AWS deployment, inference latency, cost savings or actual staff handoff.

References: https://github.com/modelcontextprotocol/python-sdk and
https://modelcontextprotocol.io/docs/tools/inspector
