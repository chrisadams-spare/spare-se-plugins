#!/usr/bin/env python3
"""
Merge newly parsed precedent rows into the cached corpus.

Invoked by the fill-rfp-matrix skill after parse_matrix.py has written
newly parsed rows. Removes existing cache rows whose source_id is in the
rebuild set (files re-parsed or removed this session), then appends the
new rows.

Usage:
    python3 merge_cache.py \
        --cache <path to precedents.jsonl> \
        [--new-rows <path to new_rows.jsonl>] \
        [--rebuild-ids <path to rebuild_ids.txt>]

--rebuild-ids points at a whitespace-separated list of Drive file ids
(added + changed + removed). If the flag is omitted or the file does not
exist, nothing is removed (cold-start case: the cache starts empty).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--new-rows", type=Path, default=None)
    p.add_argument("--rebuild-ids", type=Path, default=None)
    args = p.parse_args()

    rebuild_ids: set[str] = set()
    if args.rebuild_ids is not None and args.rebuild_ids.exists():
        rebuild_ids = set(args.rebuild_ids.read_text(encoding="utf-8").split())

    keep: list[str] = []
    if args.cache.exists():
        for line in args.cache.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            # The parser emits an explicit source_id field; fall back to the
            # prefix of id, which is formatted "<source_id>:<sheet>:<row>".
            source_id = obj.get("source_id") or str(obj.get("id", "")).split(":", 1)[0]
            if source_id not in rebuild_ids:
                keep.append(line)

    if args.new_rows is not None and args.new_rows.exists():
        for line in args.new_rows.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                keep.append(line)

    args.cache.parent.mkdir(parents=True, exist_ok=True)
    args.cache.write_text("\n".join(keep) + ("\n" if keep else ""), encoding="utf-8")
    print(f"merged: {len(keep)} total rows in corpus")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
