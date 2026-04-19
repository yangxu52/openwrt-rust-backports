# Troubleshooting

## Principle

When a newer Rust release fails on 21.02, first suspect that the repository's proven success path regressed.

Start with `python3 .agents/skills/openwrt-rust-backport/scripts/check-backport-invariants.py`.

Start by checking the `21.02 Compatibility Key Points` in `references/workflow.md`.

Only after checking those points should you assume a brand-new incompatibility.

## `cargo` or `rustc` Not Found

First suspect that host install prefix or dist extraction regressed.

Check:

- install script arguments in `Makefile`
- whether files land in the path expected by package-host builds
- whether upstream changes reintroduced `staging_dir/host` assumptions
- whether dist extraction and install prefix still form one consistent path

Typical symptom:

- Rust dist builds, but later package builds fail with `cargo: command not found`

## Dist Archive Extraction Fails

First suspect that the host extraction path regressed.

Check:

- configured `--dist-compression-formats`
- extraction command in `Host/Install`
- whether upstream now assumes decompression tools absent from a 21.02 environment

## C or ASM Crates Fail on Target Builds

First suspect that `aarch64` flag compatibility regressed.

Check:

- `TARGET_CFLAGS`
- `RUSTC_CFLAGS`
- `RUSTFLAGS`
- target linker selection
- target triple mapping

Typical symptom:

- compiler reports `unrecognized command line option '-mno-outline-atomics'`

For `aarch64`, treat newer upstream flag additions as incompatible until proven otherwise on a 21.02 buildroot.

## Upstream Patch No Longer Applies

Do not blindly drop the patch.

Start with:

- `python3 .agents/skills/openwrt-rust-backport/scripts/check-patch-drift.py`
- `python3 .agents/skills/openwrt-rust-backport/scripts/check-patch-drift.py --source-tree <path>`

Check whether the underlying issue moved to:

- a different source file
- a vendored crate version bump
- a bootstrap or build-system change
- a change already absorbed upstream
