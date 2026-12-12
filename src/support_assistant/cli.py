"""Local tools are free of cloud calls. Live commands require explicit --allow-aws."""

from __future__ import annotations

import argparse
import hashlib
import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .aws import TitanEmbedder, clients
from .contracts import canonical_bytes, corpus_digest, digest, load_corpus, parse_question
from .evaluation import load_cases, retrieval_report, write_review_sheet
from .retrieval import BM25Retriever, build_bm25_index, build_dense_index
from .service import SYSTEM_PROMPT


class NoRedirect(HTTPRedirectHandler):
    """Do not forward signed authentication headers to a redirect destination."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def signed_request(url: str, payload: dict, region: str) -> dict:
    """Sign using the normal AWS credential provider chain, never a committed secret."""
    import boto3
    from botocore.auth import SigV4Auth
    from botocore.awsrequest import AWSRequest

    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Expected an HTTPS API Gateway endpoint")
    if not parsed.hostname.endswith(f".execute-api.{region}.amazonaws.com"):
        raise ValueError("Only regional AWS API Gateway endpoints are supported")
    credentials = boto3.Session().get_credentials()
    if credentials is None:
        raise ValueError("No AWS credentials available")
    data = canonical_bytes(payload)
    request = AWSRequest(
        method="POST", url=url, data=data, headers={"Content-Type": "application/json"}
    )
    SigV4Auth(credentials.get_frozen_credentials(), "execute-api", region).add_auth(request)
    outgoing = Request(url, data=data, headers=dict(request.headers), method="POST")
    with build_opener(NoRedirect()).open(outgoing, timeout=35) as response:
        return json.loads(response.read(100000))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("evaluate-retrieval", "demo", "build-index", "review-sheet", "evaluate-live"):
        item = sub.add_parser(command)
        item.add_argument("--corpus", type=Path, default=Path("data/corpus.json"))
        item.add_argument("--cases", type=Path, default=Path("data/evaluation.jsonl"))
        item.add_argument("--split", choices=["dev", "test"], default="test")
        item.add_argument("--output", type=Path)
        if command == "demo":
            item.add_argument("--question", default="Can I return custom-cut goods?")
        if command == "build-index":
            item.add_argument("--retrieval-mode", choices=["dense", "bm25"], default="dense")
        if command in {"build-index", "evaluate-live"}:
            item.add_argument(
                "--allow-aws",
                action="store_true",
                help="Only after verifying account, credits and service coverage",
            )
            item.add_argument("--region", default="us-east-2")
        if command == "evaluate-live":
            item.add_argument("--endpoint", required=True)
            item.add_argument("--repeats", type=int, choices=[1, 2], default=1)
    args = parser.parse_args()
    needs_aws = args.command == "evaluate-live" or (
        args.command == "build-index" and args.retrieval_mode == "dense"
    )
    if needs_aws and not args.allow_aws:
        parser.error(
            "No AWS calls made. Explicit --allow-aws and verified credit coverage required."
        )
    documents = load_corpus(args.corpus)
    if args.command == "demo":
        question = parse_question({"question": args.question})
        hits = BM25Retriever(documents).retrieve(question)
        result = {
            "mode": "offline_source_browser_not_ai_answers",
            "aws_calls": 0,
            "question": question,
            "notice": "Retrieved passages are not a generated answer.",
            "sources": [
                {"id": h.document.id, "text": h.document.text, "score": round(h.score, 4)}
                for h in hits
            ],
        }
    elif args.command == "build-index":
        if not args.output:
            parser.error("--output is required")
        if args.output.exists():
            parser.error("Index output exists; select a new snapshot path before spending credits")
        if args.retrieval_mode == "bm25":
            result = build_bm25_index(documents)
        else:
            runtime, _ = clients(args.region, allow_aws=True)
            result = build_dense_index(documents, TitanEmbedder(runtime))
    else:
        cases = load_cases(args.cases, documents)
        if args.command == "review-sheet":
            if not args.output:
                parser.error("--output is required")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            write_review_sheet(cases, args.output, args.split)
            return
        if args.command == "evaluate-live":
            if not args.output:
                parser.error("--output is required")
            selected = [c for c in cases if c["split"] == args.split]
            run_id = str(uuid.uuid4())
            args.output.parent.mkdir(parents=True, exist_ok=True)
            # Exclusive create prevents silently replacing an earlier live evidence run.
            with args.output.open("x", encoding="utf-8") as stream:
                for repeat in range(args.repeats):
                    for case in selected:
                        record = {
                            "run_id": run_id,
                            "case_id": case["id"],
                            "repeat": repeat + 1,
                            "question_sha256": hashlib.sha256(
                                case["question"].encode()
                            ).hexdigest(),
                            "timestamp_utc": datetime.now(UTC).isoformat(),
                            "region": args.region,
                            "corpus_sha256": corpus_digest(documents),
                            "cases_sha256": digest(selected),
                            "system_prompt_sha256": hashlib.sha256(
                                SYSTEM_PROMPT.encode()
                            ).hexdigest(),
                        }
                        stop = False
                        try:
                            record["response"] = signed_request(
                                args.endpoint, {"question": case["question"]}, args.region
                            )
                        except HTTPError as exc:
                            record["error"] = {"type": "http_error", "status": exc.code}
                            stop = exc.code in (401, 403)
                        except (OSError, ValueError):
                            record["error"] = {"type": "client_or_transport_error"}
                            stop = True
                        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                        stream.flush()
                        if stop:
                            return
            return
        result = retrieval_report(BM25Retriever(documents), cases, documents, args.split)
    text = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8", newline="\n")
    else:
        print(text, end="")
