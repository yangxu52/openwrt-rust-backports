#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys


SCRIPT_DIR = Path(__file__).resolve().parent


class PreflightError(RuntimeError):
    pass


def run_json_script(script_name: str, extra_args: list[str]) -> dict:
    cmd = [sys.executable, str(SCRIPT_DIR / script_name), *extra_args, "--format", "json"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode not in (0, 1):
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        raise PreflightError(f"{script_name} failed: {detail}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise PreflightError(f"{script_name} did not produce valid JSON: {exc}") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the Rust 21.02 backport preflight: resolve target version, refresh Makefile metadata, check invariants, and inspect patch drift."
    )
    parser.add_argument("spec", nargs="?", default="latest", help="Rust version spec: latest, stable, X.Y, X.Y.x, or X.Y.Z")
    parser.add_argument("--repo-root", default=".", help="repository root")
    parser.add_argument("--makefile", default="Makefile", help="Makefile path")
    parser.add_argument("--source-tree", help="prepared upstream Rust source tree for patch --dry-run")
    parser.add_argument("--write-makefile", action="store_true", help="write Makefile changes instead of dry-run")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="output format")
    return parser


def summarize_status(invariants: dict, patch_drift: dict) -> tuple[int, int, int]:
    passes = invariants["summary"]["pass"] + patch_drift["summary"]["pass"]
    warns = invariants["summary"]["warn"] + patch_drift["summary"]["warn"]
    fails = invariants["summary"]["fail"] + patch_drift["summary"]["fail"]
    return passes, warns, fails


def text_output(payload: dict) -> None:
    resolved = payload["resolved_release"]
    refresh = payload["makefile_refresh"]
    invariants = payload["invariants"]
    patch_drift = payload["patch_drift"]
    passes, warns, fails = payload["summary"]["pass"], payload["summary"]["warn"], payload["summary"]["fail"]

    print(f"repo_root: {payload['repo_root']}")
    print(f"requested_spec: {payload['requested_spec']}")
    print(f"resolved_version: {resolved['resolved_version']}")
    print(f"branch: {resolved['branch']}")
    if resolved.get("stable_date"):
        print(f"stable_date: {resolved['stable_date']}")
    print(f"release_url: {resolved['release_url']}")
    print(f"source_sha256: {resolved.get('source_sha256')}")
    print()

    print("[makefile-refresh]")
    for item in refresh["changes"]:
        marker = "changed" if item["changed"] else "unchanged"
        print(f"  {item['name']}: {item['old']} -> {item['new']} ({marker})")
    print(f"  write: {'yes' if refresh['write'] else 'no'}")
    print(f"  wrote: {'yes' if refresh['wrote'] else 'no'}")
    print()

    print("[invariants]")
    print(
        f"  pass={invariants['summary']['pass']} warn={invariants['summary']['warn']} fail={invariants['summary']['fail']}"
    )
    for check in invariants["checks"]:
        print(f"  {check['status']:>4} {check['name']}: {check['detail']}")
    print()

    print("[patch-drift]")
    print(
        f"  pass={patch_drift['summary']['pass']} warn={patch_drift['summary']['warn']} fail={patch_drift['summary']['fail']}"
    )
    for report in patch_drift["reports"]:
        status = report["dry_run_status"] or "WARN"
        subject = f" subject={report['subject']}" if report.get("subject") else ""
        print(f"  {status:>4} {report['patch']}{subject}")
        if report["touched_files"]:
            print(f"       touched_files: {', '.join(report['touched_files'])}")
        if report["file_presence"]:
            present = ", ".join(f"{path}={'yes' if ok else 'no'}" for path, ok in report["file_presence"].items())
            print(f"       file_presence: {present}")
        print(f"       detail: {report['detail']}")
    print()

    print(f"summary: pass={passes} warn={warns} fail={fails}")
    if payload["source_tree"] is None:
        print("note: patch drift ran in static mode only; pass --source-tree <path> for patch --dry-run")


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    repo_root = str(Path(args.repo_root).resolve())
    makefile = str(Path(args.makefile).resolve())

    resolved = run_json_script("resolve-rust-version.py", [args.spec])

    refresh_args = [args.spec, "--makefile", makefile]
    if args.write_makefile:
        refresh_args.append("--write")
    refresh = run_json_script("refresh-makefile-rust.py", refresh_args)

    invariants = run_json_script("check-backport-invariants.py", ["--repo-root", repo_root])

    patch_args = ["--repo-root", repo_root]
    if args.source_tree:
        patch_args.extend(["--source-tree", str(Path(args.source_tree).resolve())])
    patch_drift = run_json_script("check-patch-drift.py", patch_args)

    passes, warns, fails = summarize_status(invariants, patch_drift)
    payload = {
        "repo_root": repo_root,
        "requested_spec": args.spec,
        "source_tree": str(Path(args.source_tree).resolve()) if args.source_tree else None,
        "resolved_release": resolved,
        "makefile_refresh": refresh,
        "invariants": invariants,
        "patch_drift": patch_drift,
        "summary": {"pass": passes, "warn": warns, "fail": fails},
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        text_output(payload)

    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
