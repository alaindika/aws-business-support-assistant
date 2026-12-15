"""Run from the repository root with an explicitly pinned BM25 snapshot."""

import argparse
from pathlib import Path

from .backend import PolicyTools
from .server import create_server

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--index", type=Path, required=True)
parser.add_argument("--index-sha256", required=True)
parser.add_argument("--state-dir", type=Path, default=Path("artifacts/mcp-local"))
args = parser.parse_args()
backend = PolicyTools(args.index, args.index_sha256, args.state_dir)
create_server(backend).run(transport="stdio")
