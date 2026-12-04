"""The documentation's screenshots (docs/assets/*.png), from a component made from this template.

Usage: take.py [--keep] [name ...]   (mise run docs:screenshots; names: only those shots)

Generates Pantry (every feature) into a temporary folder, puts tools/screenshots/pantry/ over the
starter, starts its dev Home Assistant on port 8131 (Docker), adds the integration and runs
shots.py in it. --keep leaves the folder and the container for another run.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from copier import run_copy

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
ASSETS = ROOT / "docs" / "assets"
WORK = Path(tempfile.gettempdir()) / "ha-integration-kit-screenshots"
PORT = "8131"
ANSWERS = {
    "domain": "pantry",
    "name": "Pantry",
    "github_repo": "MarZab/ha-pantry",
    "panel": True,
    "starter": True,
    "features": ["assist", "database", "dev", "entities", "grants"],
}


def mise(*args: str, cwd: Path) -> None:
    skip = ("VIRTUAL_ENV", "DOMAIN", "UV_PROJECT_ENVIRONMENT")
    env = {k: v for k, v in os.environ.items() if k not in skip}
    subprocess.run(["mise", *args], cwd=cwd, check=True, env=env)


def generate() -> Path:
    out = WORK / "ha-pantry"
    if out.exists():
        return out
    run_copy(str(ROOT), out, data=ANSWERS, defaults=True, quiet=True, vcs_ref="HEAD")
    for test in (out / "tests").glob("test_*.py"):
        test.unlink()  # the starter's; Pantry is only for pictures
    shutil.copytree(HERE / "pantry", out, dirs_exist_ok=True)
    mise_toml = out / "mise.toml"
    mise_toml.write_text(mise_toml.read_text().replace('DEV_PORT = "8123"', f'DEV_PORT = "{PORT}"'))
    mise("trust", "-q", cwd=out)
    mise("run", "setup", cwd=out)
    return out


def main(argv: list[str]) -> int:
    keep = "--keep" in argv
    names = [a for a in argv if a != "--keep"]
    out = generate()
    try:
        mise("run", "dev:up", cwd=out)
        mise("run", "dev:install", cwd=out)
        script = (
            "import sys; sys.path.insert(0, 'tools/kit/scripts'); import devenv; "
            f"devenv.prepare(); devenv.playwright({str(HERE / 'shots.py')!r}, *sys.argv[1:])"
        )
        mise("exec", "--", "python", "-c", script, str(ASSETS), *names, cwd=out)
    finally:
        if not keep:
            mise("run", "dev:down", cwd=out)
            shutil.rmtree(WORK, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
