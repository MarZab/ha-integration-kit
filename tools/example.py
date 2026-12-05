"""The kit's examples: integrations in examples/<name>/, each generated from the kit and then
put over the starter. The docs' examples and screenshots come from them.

Usage: example.py <name> up [--fresh] | down [--clean] | check | path
(mise run example:<name>:up, :down, :check)

up       Generates the example when it is not there yet (--fresh: again, from the kit as it is
         now), copies examples/<name>/ over it, starts its dev Home Assistant on the example's
         port and adds the integration. Log in as dev/dev (admin) or user/user.
down     Stops it; --clean also removes the generated folder.
check    Generates it again and runs its `mise run check`, as CI runs a component's.
path     Prints the generated folder.

examples/<name>/example.json holds the copier answers, the dev Home Assistant's port and the
starter's files the example replaces (`remove`, globs); it is not copied.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from copier import run_copy

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
IMAGE = "ghcr.io/home-assistant/home-assistant"


@dataclass
class Example:
    name: str

    @property
    def source(self) -> Path:
        return EXAMPLES / self.name

    @property
    def settings(self) -> dict:  # type: ignore[type-arg]
        return json.loads((self.source / "example.json").read_text())

    @property
    def work(self) -> Path:
        # Outside the repository: a folder shared with another system gets no build output.
        return Path(tempfile.gettempdir()) / f"ha-integration-kit-{self.name}"

    @property
    def out(self) -> Path:
        return self.work / f"ha-{self.name}"

    @property
    def port(self) -> str:
        return str(self.settings["port"])

    def mise(self, *args: str) -> None:
        skip = ("VIRTUAL_ENV", "DOMAIN", "UV_PROJECT_ENVIRONMENT")
        env = {k: v for k, v in os.environ.items() if k not in skip}
        subprocess.run(["mise", *args], cwd=self.out, check=True, env=env)

    def remove(self) -> None:
        """The generated folder removed. The dev Home Assistant's container writes .dev/ as
        root, which a Linux user cannot remove: that goes through the Home Assistant image."""
        try:
            shutil.rmtree(self.work)
        except FileNotFoundError:
            pass
        except PermissionError:
            tags = subprocess.run(
                ["docker", "images", IMAGE, "--format", "{{.Tag}}"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.split()
            volume = f"{self.work}:/work"
            command = ["docker", "run", "--rm", "--entrypoint", "rm", "-v", volume]
            subprocess.run(
                [*command, f"{IMAGE}:{tags[0]}", "-rf", f"/work/{self.out.name}"], check=True
            )
            shutil.rmtree(self.work)

    def generate(self, fresh: bool = False) -> Path:
        """The example in `out`, from the kit's working tree; its files copied over it again."""
        if fresh and self.work.exists():
            if (self.out / ".dev").exists():
                self.mise("run", "dev:down")
            self.remove()
        if not self.out.exists():
            settings = self.settings
            run_copy(
                str(ROOT),
                self.out,
                data={**settings["answers"], "dev_port": int(self.port)},
                defaults=True,
                quiet=True,
                vcs_ref="HEAD",
            )
            for pattern in settings.get("remove", []):
                for path in self.out.glob(pattern):
                    path.unlink()
            self.mise("trust", "-q")
            self.mise("run", "setup")
        ignore = shutil.ignore_patterns("example.json")
        shutil.copytree(self.source, self.out, dirs_exist_ok=True, ignore=ignore)
        return self.out

    def up(self, fresh: bool = False) -> None:
        self.generate(fresh)
        self.mise("run", "dev:up")
        self.mise("run", "dev:install")
        domain = self.settings["answers"]["domain"]
        print(f"{self.name}: http://localhost:{self.port}/{domain} (dev/dev, or user/user)")
        print(f"Its folder: {self.out}")

    def down(self, clean: bool = False) -> None:
        if self.out.exists():
            self.mise("run", "dev:down")
        if clean:
            self.remove()

    def check(self) -> None:
        self.generate(fresh=True)
        self.mise("run", "check")


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv[:1] in (["-h"], ["--help"]) else 2
    name, command, flags = argv[0], argv[1], set(argv[2:])
    if not (EXAMPLES / name / "example.json").is_file():
        print(f"No example {name!r} in examples/")
        return 2
    example = Example(name)
    if command == "up":
        example.up(fresh="--fresh" in flags)
    elif command == "down":
        example.down(clean="--clean" in flags)
    elif command == "check":
        example.check()
    elif command == "path":
        print(example.out)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
