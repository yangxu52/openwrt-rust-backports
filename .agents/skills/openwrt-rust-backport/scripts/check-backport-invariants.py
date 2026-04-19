#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
import re
import sys


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str
    detail: str


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def extract_assignment(text: str, name: str) -> str | None:
    match = re.search(rf"^{re.escape(name)}:=(.+)$", text, re.MULTILINE)
    if not match:
        return None
    return match.group(1).strip()


def check_contains(text: str, needle: str, name: str, detail: str) -> CheckResult:
    return CheckResult(name, "PASS" if needle in text else "FAIL", detail)


def run_checks(repo_root: Path) -> list[CheckResult]:
    makefile = repo_root / "Makefile"
    config_in = repo_root / "Config.in"
    rust_host_build = repo_root / "rust-host-build.mk"
    rust_package = repo_root / "rust-package.mk"
    rust_values = repo_root / "rust-values.mk"
    patches_dir = repo_root / "patches"

    required_paths = [makefile, config_in, rust_host_build, rust_package, rust_values]
    missing = [str(path.relative_to(repo_root)) for path in required_paths if not path.exists()]
    patch_files = sorted(patches_dir.glob("*.patch")) if patches_dir.exists() else []

    results: list[CheckResult] = []
    if missing:
        results.append(CheckResult("required-files", "FAIL", f"missing required files: {', '.join(missing)}"))
        return results

    results.append(CheckResult("required-files", "PASS", "repository root contains the expected core files"))
    results.append(
        CheckResult(
            "patch-files",
            "PASS" if patch_files else "WARN",
            f"found {len(patch_files)} patch file(s)" if patch_files else "no patch files present in patches/",
        )
    )

    makefile_text = read_text(makefile)
    rust_host_text = read_text(rust_host_build)
    rust_package_text = read_text(rust_package)
    rust_values_text = read_text(rust_values)

    pkg_version = extract_assignment(makefile_text, "PKG_VERSION")
    pkg_source = extract_assignment(makefile_text, "PKG_SOURCE")
    pkg_hash = extract_assignment(makefile_text, "PKG_HASH")

    results.append(
        CheckResult(
            "pkg-version",
            "PASS" if pkg_version else "FAIL",
            f"PKG_VERSION is {pkg_version}" if pkg_version else "PKG_VERSION assignment not found",
        )
    )
    results.append(
        CheckResult(
            "pkg-source-template",
            "PASS" if pkg_source == "rustc-$(PKG_VERSION)-src.tar.xz" else "FAIL",
            f"PKG_SOURCE is {pkg_source}" if pkg_source else "PKG_SOURCE assignment not found",
        )
    )
    results.append(
        CheckResult(
            "pkg-hash-shape",
            "PASS" if pkg_hash and re.fullmatch(r"[0-9a-f]{64}", pkg_hash) else "FAIL",
            "PKG_HASH looks like a sha256 digest" if pkg_hash and re.fullmatch(r"[0-9a-f]{64}", pkg_hash) else f"unexpected PKG_HASH value: {pkg_hash}",
        )
    )
    results.append(check_contains(makefile_text, "--dist-compression-formats=gz", "dist-format-gz", "Makefile keeps gz dist artifacts"))
    results.append(check_contains(makefile_text, "tar -xzf", "host-install-tar-gz", "Host/Install still extracts dist archives with tar -xzf"))

    host_prefix_needles = [
        "RUST_UNINSTALL:=$(HOST_BUILD_PREFIX)/lib/rustlib/uninstall.sh",
        "--prefix=$(HOST_BUILD_PREFIX)",
        "--bindir=$(HOST_BUILD_PREFIX)/bin",
        "--libdir=$(HOST_BUILD_PREFIX)/lib",
        "bash '{}' --prefix=$(HOST_BUILD_PREFIX) --disable-ldconfig",
    ]
    missing_host_prefix = [needle for needle in host_prefix_needles if needle not in makefile_text]
    results.append(
        CheckResult(
            "host-prefix-layout",
            "PASS" if not missing_host_prefix else "FAIL",
            "HOST_BUILD_PREFIX layout is consistent" if not missing_host_prefix else f"missing host prefix snippets: {', '.join(missing_host_prefix)}",
        )
    )

    host_stage_needles = [
        "$(INSTALL_DIR) $(STAGING_DIR_HOSTPKG)/bin",
        "$(INSTALL_BIN) $(HOST_INSTALL_DIR)/bin/* $(STAGING_DIR_HOSTPKG)/bin/",
    ]
    missing_host_stage = [needle for needle in host_stage_needles if needle not in rust_host_text]
    results.append(
        CheckResult(
            "hostpkg-stage-copy",
            "PASS" if not missing_host_stage else "FAIL",
            "rust-host-build.mk stages host tools into STAGING_DIR_HOSTPKG" if not missing_host_stage else f"missing host staging snippets: {', '.join(missing_host_stage)}",
        )
    )

    if "-mno-outline-atomics" in rust_values_text:
        results.append(CheckResult("aarch64-no-outline-atomics", "FAIL", "rust-values.mk still contains -mno-outline-atomics"))
    else:
        results.append(CheckResult("aarch64-no-outline-atomics", "PASS", "rust-values.mk does not reintroduce -mno-outline-atomics"))

    aarch64_match = re.search(r"ifeq \(\$\(ARCH\),aarch64\)(?P<body>.*?)endif", rust_values_text, re.DOTALL)
    if not aarch64_match:
        results.append(CheckResult("aarch64-safe-block", "WARN", "no aarch64 compatibility block found in rust-values.mk"))
    elif "RUSTC_CFLAGS:=" in aarch64_match.group("body"):
        results.append(CheckResult("aarch64-safe-block", "PASS", "aarch64 compatibility block keeps explicit 21.02-safe handling"))
    else:
        results.append(CheckResult("aarch64-safe-block", "WARN", "aarch64 compatibility block exists but no explicit RUSTC_CFLAGS handling was found"))

    host_cargo_needles = ["cargo install -v", "--root $(HOST_INSTALL_DIR)"]
    missing_host_cargo = [needle for needle in host_cargo_needles if needle not in rust_host_text]
    results.append(
        CheckResult(
            "host-cargo-install",
            "PASS" if not missing_host_cargo else "FAIL",
            "rust-host-build.mk still uses cargo install into HOST_INSTALL_DIR" if not missing_host_cargo else f"missing host cargo snippets: {', '.join(missing_host_cargo)}",
        )
    )

    pkg_cargo_needles = ["cargo install -v", "--root $(PKG_INSTALL_DIR)"]
    missing_pkg_cargo = [needle for needle in pkg_cargo_needles if needle not in rust_package_text]
    results.append(
        CheckResult(
            "package-cargo-install",
            "PASS" if not missing_pkg_cargo else "FAIL",
            "rust-package.mk still uses cargo install into PKG_INSTALL_DIR" if not missing_pkg_cargo else f"missing package cargo snippets: {', '.join(missing_pkg_cargo)}",
        )
    )

    return results


def summarize(results: list[CheckResult]) -> tuple[int, int, int]:
    passes = sum(1 for result in results if result.status == "PASS")
    warns = sum(1 for result in results if result.status == "WARN")
    fails = sum(1 for result in results if result.status == "FAIL")
    return passes, warns, fails


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Check static 21.02 backport invariants for this repository.")
    parser.add_argument("--repo-root", default=".", help="repository root to inspect")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="output format")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    repo_root = Path(args.repo_root).resolve()

    results = run_checks(repo_root)
    passes, warns, fails = summarize(results)

    if args.format == "json":
        payload = {
            "repo_root": str(repo_root),
            "summary": {"pass": passes, "warn": warns, "fail": fails},
            "checks": [asdict(result) for result in results],
            "note": "static check only; does not validate buildroot behavior or patch applicability",
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"repo_root: {repo_root}")
        for result in results:
            print(f"{result.status:>4} {result.name}: {result.detail}")
        print(f"summary: pass={passes} warn={warns} fail={fails}")
        print("note: static check only; does not validate buildroot behavior or patch applicability")

    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
