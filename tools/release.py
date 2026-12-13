"""Release the kit through a pull request.

A release PR adds the `## <version>` section to CHANGELOG.md. ci.yaml runs on it like any pull
request. When it merges to main, .github/workflows/release.yaml runs CI again on the merge commit
and, if that version has no tag yet, tags it v<version> and pushes the tag (release.py --tag). The
PR's CI is the gate: a release is never tagged before its tests pass. Components pick up the newest
tag with `mise run kit:update`; there is no GitHub release to build (the kit is a template).

The version is the newest `## <version>` section of CHANGELOG.md. It is copier.yml's ha_version
(the Home Assistant release the kit is built for, v2026.12.0), or that and a fourth number for kit
changes before the next one (v2026.12.0.1).

Usage: release.py          show the pending version and whether it is released (reads only)
       release.py --tag    on main after a merge (CI): tag v<version> if it is new, after the
                           lock and frontend-drift checks, and push the tag

Only release.yaml creates a tag, and only on main after CI; nothing here pushes to main.
"""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]

# Files generated from Home Assistant's frontend at copier.yml's frontend_version: the release
# (like the weekly drift workflow, .github/workflows/drift.yaml) fails when they differ from it.
DRIFT_CHECKS = ("tools/ha_theme.py", "tools/ha_elements.py")

# A fresh CI checkout (actions/checkout) configures no git identity, and an annotated tag needs a
# tagger: release.yaml's tag job would fail with "Committer identity unknown". The tag is created
# with this identity passed inline, so release.py tags in any CI without a git config step.
TAGGER = (
    "-c",
    "user.name=github-actions[bot]",
    "-c",
    "user.email=41898282+github-actions[bot]@users.noreply.github.com",
)


class ReleaseError(Exception):
    """Why the release cannot go ahead."""


def newest_version(changelog: str) -> str:
    """The newest `## <version>` section of CHANGELOG.md."""
    found = re.search(r"^## (\S+)", changelog, re.M)
    if not found:
        raise ReleaseError("CHANGELOG.md has no `## <version>` section")
    return found.group(1)


def ha_version(copier_yml: str) -> str:
    """The Home Assistant release the kit is built for (copier.yml's ha_version default)."""
    return str(yaml.safe_load(copier_yml)["ha_version"]["default"])


def check_version(version: str, ha: str) -> None:
    """The kit's version is ha_version, or ha_version and a fourth number."""
    if not re.fullmatch(re.escape(ha) + r"(\.\d+)?", version):
        raise ReleaseError(
            f"CHANGELOG.md's newest version {version} is not for Home Assistant {ha}: "
            f"use {ha} (or {ha}.1, {ha}.2, ... for kit changes before the next release)"
        )


def git(*args: str, cwd: Path = ROOT, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise ReleaseError(f"git {' '.join(args)}: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


def pending(cwd: Path = ROOT) -> str:
    """CHANGELOG.md's newest version, checked against copier.yml's ha_version."""
    version = newest_version((cwd / "CHANGELOG.md").read_text())
    check_version(version, ha_version((cwd / "copier.yml").read_text()))
    return version


def on_remote(remote: str, tag: str, cwd: Path = ROOT) -> bool:
    """Whether `remote` already has `tag` (so the version is released)."""
    return bool(git("ls-remote", "--tags", remote, f"refs/tags/{tag}", cwd=cwd))


def plan(remote: str, cwd: Path = ROOT) -> tuple[str, bool]:
    """The release tag, and whether it must still be created (False: `remote` already has it)."""
    tag = f"v{pending(cwd)}"
    return tag, not on_remote(remote, tag, cwd)


def gates(cwd: Path = ROOT) -> None:
    """Checked again before tagging: the kit lock and the frontend-drift files are current. The
    tests are ci.yaml's (release.yaml tags only after `needs: ci` passes)."""
    if subprocess.run(["uv", "run", "python", "tools/kit_lock.py", "--check"], cwd=cwd).returncode:
        raise ReleaseError("the kit lock is out of date: mise run lock, then commit")
    for tool in DRIFT_CHECKS:
        if subprocess.run(["uv", "run", "python", tool, "--check"], cwd=cwd).returncode:
            raise ReleaseError(f"{tool} --check: the generated files differ; run {tool}")


def tag_and_push(tag: str, message: str, remote: str = "origin", cwd: Path = ROOT) -> None:
    """Create the annotated tag with a CI-safe identity (a fresh checkout configures none) and
    push it to `remote`."""
    git(*TAGGER, "tag", "--annotate", tag, "--message", message, cwd=cwd)
    git("push", remote, tag, cwd=cwd)


def tag_release(remote: str = "origin", cwd: Path = ROOT) -> str | None:
    """Tag the pending version on HEAD and push the tag, when `remote` does not have it yet.
    Returns the tag created, or None when it is already released. Runs the gates first."""
    tag, create = plan(remote, cwd)
    if not create:
        return None
    gates(cwd)
    tag_and_push(tag, f"ha-integration-kit {tag[1:]}", remote, cwd)
    return tag


def main(argv: list[str]) -> int:
    try:
        if "--tag" in argv:
            tag = tag_release()
            print(f"released {tag}" if tag else "already released: nothing to tag")
            return 0
        tag = f"v{pending()}"
        try:
            released = on_remote("origin", tag)
        except ReleaseError:
            print(f"{tag}: cannot reach origin to see whether it is released")
            return 0
        if released:
            print(f"{tag}: already released")
        else:
            print(
                f"{tag}: not released. Open a pull request with its CHANGELOG.md section; "
                "release.yaml tags it when the PR merges and CI passes."
            )
        return 0
    except ReleaseError as e:
        print(f"release: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
