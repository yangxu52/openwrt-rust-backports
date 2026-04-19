#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from _rust_release import RustReleaseError, fetch_source_sha256, resolve_version_spec


def replace_assignment(text: str, name: str, value: str) -> tuple[str, str | None]:
    pattern = re.compile(rf"^(?P<prefix>{re.escape(name)}:=)(?P<value>.*)$", re.MULTILINE)
    match = pattern.search(text)
    if not match:
        raise RustReleaseError(f"{name} assignment was not found in Makefile")
    old_value = match.group("value").strip()
    new_text = pattern.sub(rf"\g<prefix>{value}", text, count=1)
    return new_text, old_value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Resolve a Rust version online and refresh PKG_VERSION, PKG_SOURCE, and PKG_HASH in Makefile."
    )
    parser.add_argument("spec", nargs="?", default="latest", help="Rust version spec")
    parser.add_argument("--makefile", default="Makefile", help="Makefile path")
    parser.add_argument("--write", action="store_true", help="write changes back to Makefile")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="output format")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    makefile_path = Path(args.makefile).resolve()

    try:
        resolved = resolve_version_spec(args.spec)
        sha256 = fetch_source_sha256(resolved.resolved_version)
    except RustReleaseError as exc:
        parser.error(str(exc))
        return 2

    original = makefile_path.read_text(encoding="utf-8")
    updated = original
    changes: list[dict[str, str | bool]] = []

    for name, value in (
        ("PKG_VERSION", resolved.resolved_version),
        ("PKG_SOURCE", "rustc-$(PKG_VERSION)-src.tar.xz"),
        ("PKG_HASH", sha256),
    ):
        updated, old_value = replace_assignment(updated, name, value)
        changes.append({"name": name, "old": old_value or "", "new": value, "changed": old_value != value})

    wrote = False
    if args.write and updated != original:
        makefile_path.write_text(updated, encoding="utf-8", newline="\n")
        wrote = True

    payload = {
        "makefile": str(makefile_path),
        "requested_spec": args.spec,
        "resolved_version": resolved.resolved_version,
        "release_url": resolved.release_url,
        "source_sha256_url": resolved.source_sha256_url,
        "write": args.write,
        "wrote": wrote,
        "changed": any(item["changed"] for item in changes),
        "changes": changes,
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0

    print(f"makefile: {payload['makefile']}")
    print(f"requested_spec: {payload['requested_spec']}")
    print(f"resolved_version: {payload['resolved_version']}")
    print(f"release_url: {payload['release_url']}")
    print(f"source_sha256_url: {payload['source_sha256_url']}")
    for item in changes:
        marker = "changed" if item["changed"] else "unchanged"
        print(f"{item['name']}: {item['old']} -> {item['new']} ({marker})")
    if args.write:
        print("write_result: updated Makefile" if wrote else "write_result: no file changes were needed")
    else:
        print("write_result: dry-run only; re-run with --write to update Makefile")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
