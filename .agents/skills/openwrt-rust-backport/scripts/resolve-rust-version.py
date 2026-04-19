#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from _rust_release import RustReleaseError, fetch_source_sha256, resolve_version_spec


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Resolve Rust version specs such as latest, 1.95, 1.95.x, or 1.95.0 using official online metadata."
    )
    parser.add_argument("spec", nargs="?", default="latest", help="Rust version spec")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="output format")
    parser.add_argument(
        "--skip-source-hash",
        action="store_true",
        help="skip fetching the tiny remote .sha256 file for the source archive",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        resolved = resolve_version_spec(args.spec)
        payload = resolved.to_dict()
        payload["source_sha256"] = None if args.skip_source_hash else fetch_source_sha256(resolved.resolved_version)
    except RustReleaseError as exc:
        parser.error(str(exc))
        return 2

    if args.format == "json":
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0

    print(f"requested_spec: {payload['requested_spec']}")
    print(f"resolved_version: {payload['resolved_version']}")
    print(f"strategy: {payload['strategy']}")
    print(f"branch: {payload['branch']}")
    if payload["stable_date"]:
        print(f"stable_date: {payload['stable_date']}")
    print(f"release_url: {payload['release_url']}")
    print(f"source_archive: {payload['source_archive']}")
    print(f"source_url: {payload['source_url']}")
    print(f"source_sha256_url: {payload['source_sha256_url']}")
    if payload["source_sha256"]:
        print(f"source_sha256: {payload['source_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
