#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import asdict, dataclass
import re
import tomllib
import urllib.request

STABLE_MANIFEST_URL = "https://static.rust-lang.org/dist/channel-rust-stable.toml"
RELEASES_URL = "https://blog.rust-lang.org/releases/"
RELEASE_URL_TEMPLATE = "https://blog.rust-lang.org/releases/{version}"
SOURCE_ARCHIVE_TEMPLATE = "rustc-{version}-src.tar.xz"
SOURCE_URL_TEMPLATE = "https://static.rust-lang.org/dist/rustc-{version}-src.tar.xz"
SOURCE_SHA256_URL_TEMPLATE = "https://static.rust-lang.org/dist/rustc-{version}-src.tar.xz.sha256"
USER_AGENT = "openwrt-rust-backport-skill/1.0"

_LATEST_SPECS = {
    "latest",
    "stable",
    "latest-stable",
    "stable-latest",
    "latest-stable-rust",
    "latest-rust",
    "最新",
    "最新版",
    "最新稳定版",
    "稳定版",
}
_EXACT_RE = re.compile(r"^\d+\.\d+\.\d+$")
_MINOR_RE = re.compile(r"^(?P<major>\d+)\.(?P<minor>\d+)(?:\.x)?$")
_VERSION_RE = re.compile(r"(\d+\.\d+\.\d+)")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class RustReleaseError(RuntimeError):
    pass


@dataclass(frozen=True)
class ResolvedRelease:
    requested_spec: str
    resolved_version: str
    strategy: str
    branch: str
    release_url: str
    stable_date: str | None
    source_archive: str
    source_url: str
    source_sha256_url: str

    def to_dict(self) -> dict[str, str | None]:
        return asdict(self)


def fetch_text(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8")


def semver_key(version: str) -> tuple[int, int, int]:
    major, minor, patch = version.split(".")
    return int(major), int(minor), int(patch)


def branch_for_version(version: str) -> str:
    major, minor, _ = version.split(".")
    return f"{major}.{minor}.x"


def load_stable_manifest() -> dict:
    return tomllib.loads(fetch_text(STABLE_MANIFEST_URL))


def latest_stable_release() -> tuple[str, str]:
    manifest = load_stable_manifest()
    rust_version = manifest["pkg"]["rust"]["version"]
    match = _VERSION_RE.search(rust_version)
    if not match:
        raise RustReleaseError(f"unable to parse stable Rust version from manifest: {rust_version!r}")
    return match.group(1), manifest["date"]


def release_versions() -> list[str]:
    html = fetch_text(RELEASES_URL)
    versions = sorted(set(re.findall(r"Announcing Rust (\d+\.\d+\.\d+)", html)), key=semver_key, reverse=True)
    if not versions:
        raise RustReleaseError("unable to parse release versions from Rust release announcements page")
    return versions


def build_release(version: str, requested_spec: str, strategy: str, stable_date: str | None = None) -> ResolvedRelease:
    return ResolvedRelease(
        requested_spec=requested_spec,
        resolved_version=version,
        strategy=strategy,
        branch=branch_for_version(version),
        release_url=RELEASE_URL_TEMPLATE.format(version=version),
        stable_date=stable_date,
        source_archive=SOURCE_ARCHIVE_TEMPLATE.format(version=version),
        source_url=SOURCE_URL_TEMPLATE.format(version=version),
        source_sha256_url=SOURCE_SHA256_URL_TEMPLATE.format(version=version),
    )


def resolve_version_spec(spec: str | None) -> ResolvedRelease:
    requested = (spec or "latest").strip()
    normalized = requested.lower()

    if normalized in _LATEST_SPECS or requested in _LATEST_SPECS:
        version, stable_date = latest_stable_release()
        return build_release(version, requested, "latest-stable", stable_date=stable_date)

    versions = release_versions()

    if _EXACT_RE.fullmatch(requested):
        if requested not in versions:
            raise RustReleaseError(f"Rust release {requested} was not found in the official release announcements")
        return build_release(requested, requested, "exact")

    minor_match = _MINOR_RE.fullmatch(requested)
    if minor_match:
        prefix = f"{minor_match.group('major')}.{minor_match.group('minor')}."
        candidates = [version for version in versions if version.startswith(prefix)]
        if not candidates:
            raise RustReleaseError(f"no official Rust release found for branch {minor_match.group('major')}.{minor_match.group('minor')}.x")
        resolved = max(candidates, key=semver_key)
        return build_release(resolved, requested, "branch-latest")

    raise RustReleaseError(
        f"unsupported version spec {requested!r}; use latest/stable, X.Y, X.Y.x, or X.Y.Z"
    )


def fetch_source_sha256(version: str) -> str:
    text = fetch_text(SOURCE_SHA256_URL_TEMPLATE.format(version=version)).strip()
    sha256 = text.split()[0]
    if not _SHA256_RE.fullmatch(sha256):
        raise RustReleaseError(f"unexpected sha256 payload for Rust {version}: {text!r}")
    return sha256
