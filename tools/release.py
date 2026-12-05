"""Release the kit: tag the newest CHANGELOG.md version and push main and the tag.

Usage: release.py [--dry-run] [--remote NAME]

The version is the newest `## <version>` section of CHANGELOG.md. Versions follow Home
Assistant: it is copier.yml's ha_version (the release the kit is built for, v2026.12.0), or that
and a fourth number for kit changes before the next one (v2026.12.0.1). Before tagging: on main,
a clean working tree, the kit lock current, the files generated from Home Assistant's frontend
(tools/ha_theme.py, tools/ha_elements.py) current, the tag new on the remote, and the fast
tests pass.
Then, after confirmation, an annotated tag v<version> and `git push --atomic <remote> main tag`.
A tag that already exists here on this commit but not on the remote is only pushed.
Components pick up the newest tag with `mise run kit:update` (copier takes the newest tag). The
docs do not depend on releases: they deploy on any push to main that changes them.
"""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]

# Files generated from Home Assistant's frontend at copier.yml's frontend_version: the release
# (and the weekly drift workflow, .github/workflows/drift.yaml) fails when they differ from it.
DRIFT_CHECKS = ("tools/ha_theme.py", "tools/ha_elements.py")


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


def plan(remote: str, cwd: Path = ROOT) -> tuple[str, bool]:
    """The tag to release and whether it must be created (False: it exists here, push it)."""
    version = newest_version((cwd / "CHANGELOG.md").read_text())
    check_version(version, ha_version((cwd / "copier.yml").read_text()))
    tag = f"v{version}"
    if git("branch", "--show-current", cwd=cwd) != "main":
        raise ReleaseError("release from main")
    if git("status", "--porcelain", cwd=cwd):
        raise ReleaseError("commit or stash your changes first")
    if git("ls-remote", "--tags", remote, f"refs/tags/{tag}", cwd=cwd):
        raise ReleaseError(f"{tag} is already released on {remote}: add a CHANGELOG.md section")
    local = git("rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}", cwd=cwd, check=False)
    if local and local != git("rev-parse", "HEAD", cwd=cwd):
        raise ReleaseError(f"{tag} exists here on another commit ({local[:7]}): delete it first")
    return tag, not local


def main(argv: list[str]) -> int:
    dry_run = "--dry-run" in argv
    remote = argv[argv.index("--remote") + 1] if "--remote" in argv else "origin"
    try:
        tag, create = plan(remote)
        lock = ["uv", "run", "python", "tools/kit_lock.py", "--check"]
        if subprocess.run(lock, cwd=ROOT).returncode:
            raise ReleaseError("the kit lock is out of date: mise run lock, then commit")
        for tool in DRIFT_CHECKS:
            if subprocess.run(["uv", "run", "python", tool, "--check"], cwd=ROOT).returncode:
                raise ReleaseError(f"{tool} --check: the generated files differ, run {tool}")
        if subprocess.run(["uv", "run", "pytest", "-q"], cwd=ROOT).returncode:
            raise ReleaseError("the tests fail")
    except ReleaseError as e:
        print(f"release: {e}", file=sys.stderr)
        return 1
    head = git("log", "-1", "--format=%h %s")
    print(f"\n{'tag' if create else 'push the existing tag'} {tag} on {head}")
    print(f"then: git push --atomic {remote} main {tag}")
    if dry_run:
        print("(dry run: nothing changed)")
        return 0
    if input(f"Release {tag}? [y/N] ").strip().lower() != "y":
        print("nothing changed")
        return 1
    if create:
        version = tag[1:]
        git("tag", "-a", tag, "-m", f"ha-integration-kit {version}")
    git("push", "--atomic", remote, "main", tag)
    print(f"released {tag}: components take it with `mise run kit:update`")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
