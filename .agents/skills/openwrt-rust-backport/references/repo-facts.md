# Repository Facts

## Purpose

This repository maintains the Rust backport for OpenWrt 21.02.

The repository root is the package directory that finally lands at:

`feeds/packages/lang/rust`

## Authoritative Files

Trust the current files in the repository root:

- `Makefile`
- `Config.in`
- `rust-host-build.mk`
- `rust-package.mk`
- `rust-values.mk`
- `patches/*.patch`

`docs/rust-backport-21.02.md` is historical background only.

## Branching

The repository uses version branches.

Packaging truth comes from `Makefile`.

At the time this skill was written:

- observed branch: `1.94.x`
- observed `PKG_VERSION`: `1.94.1`

If branch name and `PKG_VERSION` disagree, trust `Makefile` and call out the mismatch.

## Current 21.02 Defaults

These are current repository facts, not generic upstream assumptions:

- Rust source comes from `https://static.rust-lang.org/dist/`
- source archive is `rustc-$(PKG_VERSION)-src.tar.xz`
- bootstrap dist format is `gz`
- host tools install under `$(HOST_BUILD_PREFIX)`
- `rust-values.mk` keeps 21.02-safe `aarch64` handling by not unconditionally restoring newer upstream flags
