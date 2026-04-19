---
name: openwrt-rust-backport
description: Use for this repository, which maintains the OpenWrt 21.02 Rust backport placed into feeds/packages/lang/rust. Trigger when asked to backport the latest Rust, stable Rust, or a specific Rust version such as 1.95 or 1.95.0 onto 21.02, and reuse the proven 21.02 backport path for maintenance, troubleshooting, and upgrades.
---

# OpenWrt Rust Backport

This skill serves this repository.

## Scope

This skill is for:

- Sustaining future Rust version backports on OpenWrt 21.02 by reusing this repository's proven success path
- Maintaining the Rust package files that are shipped into `feeds/packages/lang/rust`
- Upgrading a version branch such as `1.94.x` while preserving 21.02-specific compatibility fixes
- Troubleshooting `rust/host` and Rust leaf package failures against known 21.02 failure modes

This skill is not for:

- Treating this repository as a complete feed tree
- Treating `docs/rust-backport-21.02.md` as the source of truth for current repository state
- General Rust packaging work for release lines that already ship `lang/rust` upstream

## Core Objective

Do not rediscover 21.02 compatibility from scratch when a new Rust release appears.

Reuse the proven 21.02 backport path already encoded in this repository, then carry it forward with the smallest necessary delta when upstream Rust packaging changes.

## Repository Facts

Read [references/repo-facts.md](references/repo-facts.md) before making non-trivial changes.

## Working Rules

1. Assume the repository root maps to `feeds/packages/lang/rust`.
2. Prefer OpenWrt 21.02 compatibility over following newer upstream packaging structure unchanged.
3. Treat `Makefile` `PKG_VERSION`, `PKG_HASH`, source URL, dist format, host install layout, and patch set as a single compatibility surface.
4. When upstream changes package macros or patches, re-check `Makefile`, `rust-values.mk`, `rust-host-build.mk`, and `rust-package.mk` together instead of patching one file in isolation.
5. Preserve the 21.02 compatibility key points in `references/workflow.md` unless there is strong evidence that the newer source no longer needs them.
6. When a historical note conflicts with current files, trust current files.

## References

- Workflow: [references/workflow.md](references/workflow.md)
- Troubleshooting: [references/troubleshooting.md](references/troubleshooting.md)
- Repository facts: [references/repo-facts.md](references/repo-facts.md)

## Automation

- `python3 .agents/skills/openwrt-rust-backport/scripts/backport-preflight.py <spec> [--source-tree <path>]`
- `python3 .agents/skills/openwrt-rust-backport/scripts/resolve-rust-version.py <spec>`
- `python3 .agents/skills/openwrt-rust-backport/scripts/refresh-makefile-rust.py <spec> [--write]`
- `python3 .agents/skills/openwrt-rust-backport/scripts/check-backport-invariants.py`
- `python3 .agents/skills/openwrt-rust-backport/scripts/check-patch-drift.py [--source-tree <path>]`

## Output Expectations

When reporting results, state:

- What changed
- Why it was needed to preserve or extend the proven 21.02 backport path
- How it was validated
- What remains unverified if a buildroot test was not run
