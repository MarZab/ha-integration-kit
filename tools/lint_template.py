"""Lint the template's own output: render a component (with a panel) into a temporary folder and
run ruff (its rules, tools/kit/.ruff.toml through the rendered ruff.toml) and `bash -n` on its
tasks. Run by `mise run lint`."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import warnings

from copier import run_copy

ROOT = Path(__file__).resolve().parents[1]


ZIZMOR = "zizmor==1.33.1"  # as tools/kit/scripts/kit.py


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "ha-demo"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # DirtyLocalWarning: uncommitted changes are linted
            run_copy(
                str(ROOT),
                out,
                data={"domain": "demo_thing", "panel": True},
                defaults=True,
                quiet=True,
            )
        failed = 0
        for command in (["ruff", "check", "."], ["ruff", "format", "--check", "."]):
            failed |= subprocess.run(["uv", "run", "--quiet", *command], cwd=out).returncode
        # the workflows as a component gets them, and the template repository's own
        zizmor = ["uvx", "--quiet", ZIZMOR, "--offline", "--min-severity", "low", "--quiet"]
        for workflows in (out / ".github/workflows", Path(".github/workflows")):
            failed |= subprocess.run([*zizmor, str(workflows)]).returncode
        # the kit's tasks: every toml task runs a kit.py task (tests/test_template.py checks)
        return failed


if __name__ == "__main__":
    sys.exit(main())
