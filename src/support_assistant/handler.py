"""API Gateway HTTP API v2 handler. IAM authentication is enforced by the gateway."""

from __future__ import annotations

import base64
import json
import logging
import os
import uuid
from functools import lru_cache
from typing import Any

from .aws import BedrockGenerator, LiveUsageDisabled, TitanEmbedder, clients, read_index
from .contracts import ContractError, parse_question
from .retrieval import BM25Retriever, DenseRetriever
from .service import SupportService

LOG = logging.getLogger(__name__)
LOG.setLevel(logging.INFO)


@lru_cache(maxsize=1)
def get_service() -> SupportService:
    if os.environ.get("MODEL_CALLS_ENABLED", "false") != "true":
        raise LiveUsageDisabled("Model calls disabled")
    retrieval_mode = os.environ.get("RETRIEVAL_MODE", "dense")
    if retrieval_mode not in {"dense", "bm25"}:
        raise ContractError("Unsupported retrieval mode")
    runtime, s3 = clients(os.environ["AWS_REGION"], allow_aws=True)
    index = read_index(
        s3, os.environ["INDEX_BUCKET"], os.environ["INDEX_KEY"], os.environ["INDEX_SHA256"]
    )
    if retrieval_mode == "bm25":
        retriever = BM25Retriever.from_index(index)
    else:
        embedder = TitanEmbedder(runtime, os.environ["EMBEDDING_MODEL_ID"])
        retriever = DenseRetriever(index, embedder)
    return SupportService(retriever, BedrockGenerator(runtime, os.environ["GENERATION_MODEL_ID"]))


def reply(code: int, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": code,
        "headers": {
            "content-type": "application/json",
            "cache-control": "no-store",
            "x-content-type-options": "nosniff",
        },
        "body": json.dumps(payload, ensure_ascii=False, allow_nan=False),
    }


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    request_id = getattr(context, "aws_request_id", None) or str(uuid.uuid4())
    status_code = 500
    request_validated = False
    try:
        if event.get("version") != "2.0" or event.get("routeKey") != "POST /ask":
            status_code = 404
            return reply(404, {"error": "route_not_found", "request_id": request_id})
        headers = {k.lower(): v for k, v in event.get("headers", {}).items()}
        if headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            status_code = 415
            return reply(415, {"error": "application_json_required", "request_id": request_id})
        raw = event.get("body", "")
        if not isinstance(raw, str) or len(raw) > 16000:
            raise ContractError("Invalid request body")
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw, validate=True).decode("utf-8")
        if len(raw.encode("utf-8")) > 8000:
            status_code = 413
            return reply(413, {"error": "request_too_large", "request_id": request_id})
        question = parse_question(json.loads(raw))
        request_validated = True
        result = get_service().ask(question)
        status_code = 200
        return reply(
            200,
            {
                **result,
                "retrieval_mode": os.environ.get("RETRIEVAL_MODE", "dense"),
                "request_id": request_id,
            },
        )
    except (ContractError, ValueError, UnicodeError, TypeError):
        status_code = 503 if request_validated else 400
        error = "upstream_contract_error" if request_validated else "invalid_request"
        return reply(status_code, {"error": error, "request_id": request_id})
    except LiveUsageDisabled:
        status_code = 503
        return reply(503, {"error": "live_usage_disabled", "request_id": request_id})
    except Exception:
        # Do not log prompts, raw exceptions, generated answers, credentials or customer text.
        status_code = 503
        return reply(503, {"error": "service_unavailable", "request_id": request_id})
    finally:
        LOG.info(json.dumps({"request_id": request_id, "status_code": status_code}))
