#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
import re
import shutil
import subprocess
import sys


@dataclass(frozen=True)
class PatchReport:
    patch: str
    subject: str | None
    touched_files: list[str]
    file_presence: dict[str, bool]
    dry_run_status: str | None
    detail: str


SUBJECT_RE = re.compile(r"^Subject:\s*(.+)$", re.MULTILINE)
DIFF_FILE_RE = re.compile(r"^(?:---|\+\+\+) [ab]/(.+)$", re.MULTILINE)


def parse_patch_metadata(path: Path) -> tuple[str | None, list[str]]:
    text = path.read_text(encoding="utf-8")
    subject_match = SUBJECT_RE.search(text)
    subject = subject_match.group(1).strip() if subject_match else None
    touched = sorted(set(DIFF_FILE_RE.findall(text)))
    return subject, touched


def run_patch_dry_run(source_tree: Path, patch_file: Path, strip: int) -> tuple[str, str]:
    if shutil.which("patch") is None:
        return "WARN", "system patch command not found; skipped dry-run"

    proc = subprocess.run(
        ["patch", "--dry-run", f"-p{strip}", "-d", str(source_tree), "-i", str(patch_file)],
        capture_output=True,
        text=True,
    )
    output = "\n".join(part for part in (proc.stdout.strip(), proc.stderr.strip()) if part).strip()
    output = output or "patch --dry-run finished without output"

    if proc.returncode == 0:
        return "PASS", output

    lowered = output.lower()
    if "reversed (or previously applied) patch detected" in lowered or "previously applied" in lowered:
        return "WARN", output
    return "FAIL", output


def collect_reports(repo_root: Path, patches_dir: Path, source_tree: Path | None, strip: int) -> list[PatchReport]:
    patch_files = sorted(patches_dir.glob("*.patch"))
    reports: list[PatchReport] = []

    for patch_file in patch_files:
        subject, touched_files = parse_patch_metadata(patch_file)
        file_presence: dict[str, bool] = {}
        dry_run_status: str | None = None
        detail_parts: list[str] = []

        if not touched_files:
            detail_parts.append("no touched files parsed from patch")

        if source_tree is not None:
            for rel in touched_files:
                file_presence[rel] = (source_tree / rel).exists()
            missing = [rel for rel, present in file_presence.items() if not present]
            if missing:
                detail_parts.append(f"missing in source tree: {', '.join(missing)}")

            dry_run_status, dry_run_detail = run_patch_dry_run(source_tree, patch_file, strip)
            detail_parts.append(dry_run_detail)
        else:
            detail_parts.append("static analysis only; no source tree provided for patch --dry-run")

        reports.append(
            PatchReport(
                patch=str(patch_file.relative_to(repo_root)),
                subject=subject,
                touched_files=touched_files,
                file_presence=file_presence,
                dry_run_status=dry_run_status,
                detail=" | ".join(detail_parts),
            )
        )

    return reports


def summarize(reports: list[PatchReport]) -> tuple[int, int, int]:
    passes = warns = fails = 0
    for report in reports:
        if report.dry_run_status is None:
            warns += 1
            continue
        if report.dry_run_status == "PASS":
            passes += 1
        elif report.dry_run_status == "WARN":
            warns += 1
        else:
            fails += 1
    return passes, warns, fails


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check patch drift for this Rust backport. Static mode inspects patch metadata; --source-tree also runs patch --dry-run."
    )
    parser.add_argument("--repo-root", default=".", help="repository root")
    parser.add_argument("--patches-dir", default="patches", help="patch directory relative to repo root")
    parser.add_argument("--source-tree", help="path to an extracted upstream Rust source tree for patch --dry-run")
    parser.add_argument("--strip", type=int, default=1, help="patch strip level for --dry-run")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="output format")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    patches_dir = (repo_root / args.patches_dir).resolve()
    source_tree = Path(args.source_tree).resolve() if args.source_tree else None

    if not patches_dir.exists():
        parser.error(f"patch directory does not exist: {patches_dir}")
        return 2

    reports = collect_reports(repo_root, patches_dir, source_tree, args.strip)
    passes, warns, fails = summarize(reports)

    if args.format == "json":
        payload = {
            "repo_root": str(repo_root),
            "patches_dir": str(patches_dir),
            "source_tree": str(source_tree) if source_tree else None,
            "summary": {"pass": passes, "warn": warns, "fail": fails},
            "reports": [asdict(report) for report in reports],
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"repo_root: {repo_root}")
        print(f"patches_dir: {patches_dir}")
        if source_tree:
            print(f"source_tree: {source_tree}")
        else:
            print("source_tree: <not provided>")
        for report in reports:
            status = report.dry_run_status or "WARN"
            subject = f" subject={report.subject}" if report.subject else ""
            print(f"{status:>4} {report.patch}{subject}")
            if report.touched_files:
                print(f"     touched_files: {', '.join(report.touched_files)}")
            if report.file_presence:
                present = ", ".join(f"{path}={'yes' if ok else 'no'}" for path, ok in report.file_presence.items())
                print(f"     file_presence: {present}")
            print(f"     detail: {report.detail}")
        print(f"summary: pass={passes} warn={warns} fail={fails}")
        if source_tree is None:
            print("note: static analysis only; pass --source-tree <path> to run patch --dry-run")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
