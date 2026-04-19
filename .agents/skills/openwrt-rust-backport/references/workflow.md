# Workflow

## Purpose

Use this workflow for maintenance and version upgrades in this repository.

The goal is to carry newer Rust releases forward without re-deriving the 21.02 fixes from scratch.

## Automation Scripts

Run these from the repository root:

- `python3 .agents/skills/openwrt-rust-backport/scripts/backport-preflight.py latest`
- `python3 .agents/skills/openwrt-rust-backport/scripts/backport-preflight.py 1.95`
- `python3 .agents/skills/openwrt-rust-backport/scripts/resolve-rust-version.py latest`
- `python3 .agents/skills/openwrt-rust-backport/scripts/resolve-rust-version.py 1.95`
- `python3 .agents/skills/openwrt-rust-backport/scripts/refresh-makefile-rust.py latest`
- `python3 .agents/skills/openwrt-rust-backport/scripts/check-backport-invariants.py`
- `python3 .agents/skills/openwrt-rust-backport/scripts/check-patch-drift.py`

Use them like this:

- `backport-preflight.py`: run the common preflight sequence in one command
- `resolve-rust-version.py`: resolve `latest`, `stable`, `1.95`, `1.95.x`, or `1.95.0` from official online metadata
- `refresh-makefile-rust.py`: refresh `PKG_VERSION`, `PKG_SOURCE`, and `PKG_HASH` from official online metadata without downloading the Rust source tarball itself
- `check-backport-invariants.py`: run a static precheck over the repository's 21.02 compatibility key points
- `check-patch-drift.py`: inspect patch metadata, changed paths, and optionally run `patch --dry-run` against a prepared upstream Rust source tree

## 21.02 Compatibility Key Points

Check these first whenever a newer Rust release is backported.

### 1. Host install prefix and dist extraction

Keep these `Makefile` properties aligned:

- dist artifacts are built in `gz` format
- host install extracts them with `tar -xzf`
- host tools install under `$(HOST_BUILD_PREFIX)`
- uninstall and install paths stay aligned with `$(HOST_BUILD_PREFIX)`

Reason:

- 21.02 package-host PATH resolution follows the hostpkg layout
- newer upstream extraction paths may assume host tools that are absent in a 21.02 environment

Regression signs:

- Rust dist builds, but later package builds fail with `cargo: command not found`

### 2. `aarch64` toolchain flag compatibility

Keep `rust-values.mk` in the current 21.02-safe shape:

- do not unconditionally restore newer upstream `aarch64` flags
- treat unconditional `-mno-outline-atomics` as incompatible until re-validated on 21.02

Reason:

- this is a 21.02 cross-toolchain compatibility issue, not a Rust source logic issue

Regression signs:

- compiler reports `unrecognized command line option '-mno-outline-atomics'`

## Baseline Check

Before changing anything, inspect:

- target version from `resolve-rust-version.py`
- `Makefile` for version, hash, source URL, dist/install behavior
- `rust-values.mk` for target triple mapping, linker flags, target C flags, cargo env
- `rust-host-build.mk` for host cargo install behavior
- `rust-package.mk` for package-side cargo install behavior
- `patches/` for source-level compatibility deltas

## Upgrade Checklist

1. Resolve the target release with `resolve-rust-version.py`.
   Reason: user input may be `latest`, `stable`, `1.95`, or `1.95.x`, and this step turns it into one exact upstream release.
   Shortcut: `backport-preflight.py` already does this.
2. Import a newer upstream `lang/rust` tree as input, not as drop-in truth.
   Reason: 21.02-specific compatibility is not guaranteed upstream.
3. Refresh `Makefile` metadata with `refresh-makefile-rust.py`, usually in dry-run first and then with `--write`.
   Reason: this updates `PKG_VERSION`, `PKG_SOURCE`, and `PKG_HASH` from small online metadata files instead of downloading the source tarball.
   Shortcut: `backport-preflight.py` already does the dry-run form.
4. Run `check-backport-invariants.py`.
   Reason: upstream changes most often regress the repository's 21.02 compatibility key points first.
   Shortcut: `backport-preflight.py` already does this.
5. Run `check-patch-drift.py`, and if a source tree is ready, pass `--source-tree <path>`.
   Look for: file moves, missing touched files, dry-run failures, or patches that appear already absorbed upstream.
   Shortcut: `backport-preflight.py --source-tree <path>` already does this.
6. Re-evaluate each local patch against the new source tree.
   Look for: vendored crate changes, bootstrap/build-system changes, or fixes already absorbed upstream.
7. Re-check target flags and triple mapping, especially `aarch64`, `arm`, and `musl`.
   Reason: newer upstream toolchain assumptions often surface here.
8. Keep repository-specific compatibility changes small and easy to carry into the next version branch.

## Validation Order

If a buildroot is available:

1. `make package/feeds/packages/rust/host/compile V=s`
   Reason: host tool availability is the first gate.
2. Build a real Rust leaf package using `feeds/packages/lang/rust/rust-package.mk`
   Reason: this confirms the backport works end to end, not only in `rust/host`.
