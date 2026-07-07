#!/usr/bin/env python3
"""
Write the corpus manifest (state.json) after a walk or diff/rebuild.

Invoked by the fill-rfp-matrix skill at the end of a corpus refresh.
Stamps parser_version from parse_matrix.PARSER_VERSION so the scripts,
not prose, are the source of truth for the parser version.

Usage:
    python3 write_state.py \
        --state <path to state.json> \
        --files-json <path to drive_files.json>

drive_files.json is a JSON array of objects with at least "id" and
"modifiedTime" keys: the metadata-only Drive listing from the diff step
(or the full walk on a cold start).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# parse_matrix.py lives in the same scripts/ directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_matrix import PARSER_VERSION  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", type=Path, required=True)
    p.add_argument("--files-json", type=Path, required=True)
    args = p.parse_args()

    drive_files = json.loads(args.files_json.read_text(encoding="utf-8"))
    state = {
        "parser_version": PARSER_VERSION,
        "last_walk_at": datetime.now(timezone.utc).isoformat(),
        "files": {f["id"]: f["modifiedTime"] for f in drive_files},
    }
    args.state.parent.mkdir(parents=True, exist_ok=True)
    args.state.write_text(json.dumps(state, indent=2), encoding="utf-8")
    print("state.json updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
