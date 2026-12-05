"""The documentation's screenshots (docs/assets/*.png), taken in Pantry, the kit's example.

Usage: take.py [--keep] [name ...]   (mise run docs:screenshots; names: only those shots)

Generates Pantry again from the kit as it is now (tools/example.py), starts its dev Home
Assistant (Docker), adds the integration and runs shots.py in it. --keep leaves Pantry running
(as mise run example:pantry:up does); otherwise it is stopped and removed.
"""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from example import ROOT, Example

HERE = Path(__file__).resolve().parent
ASSETS = ROOT / "docs" / "assets"


def main(argv: list[str]) -> int:
    keep = "--keep" in argv
    names = [a for a in argv if a != "--keep"]
    pantry = Example("pantry")
    try:
        pantry.up(fresh=True)
        script = (
            "import sys; sys.path.insert(0, 'tools/kit/scripts'); import devenv; "
            f"devenv.prepare(); devenv.playwright({str(HERE / 'shots.py')!r}, *sys.argv[1:])"
        )
        pantry.mise("exec", "--", "python", "-c", script, str(ASSETS), *names)
    finally:
        if not keep:
            pantry.down(clean=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
