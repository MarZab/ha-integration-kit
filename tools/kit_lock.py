"""Write template/.kit-lock.json: the template-owned files a component may not edit, their
sha256 (first 16 hex digits), and the files each feature needs (see
template/tools/kit/scripts/kitlock.py, which reads it in a component).

Usage: kit_lock.py [--check]   (--check: exit 1 when the lock is out of date, change nothing)

Kit files are the plain (non-.jinja) files below KIT_ROOTS, minus the component-owned starters
copier writes only once (_skip_if_exists in copier.yml); "{domain}" stands for the domain. A
file or folder named "{% if <answer> %}<name>{% endif %}" exists only with that answer (panel,
or a feature: database, grants, ...; frontend: the panel or cards): the lock lists the file
under "needs" for it.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys

import yaml

CONDITIONAL = re.compile(r"\{% if (\w+) %\}([^{}]+)\{% endif %\}")
ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "template"
LOCK = TEMPLATE / ".kit-lock.json"
KIT_ROOTS = (
    "tools/kit",
    "custom_components/{{domain}}/_kit",
    "{% if frontend %}frontend{% endif %}/src/kit",
    "{% if frontend %}frontend{% endif %}/test/kit",
    "{% if frontend %}vite.config.ts{% endif %}",
    "{% if frontend %}tsconfig.json{% endif %}",
    "tests/kit",
    ".github",
)


def skipped() -> set[str]:
    copier = yaml.safe_load((ROOT / "copier.yml").read_text())
    return {p.replace("{{ domain }}", "{{domain}}") for p in copier["_skip_if_exists"]}


def conditions(path: str) -> tuple[str, list[str]]:
    """The component path of a template path, and the answers it needs."""
    needs = []
    while match := CONDITIONAL.search(path):
        path = path.replace(match.group(0), match.group(2), 1)
        needs.append(match.group(1))
    return path, needs


def kit_files() -> tuple[dict[str, str], dict[str, list[str]]]:
    """Digest by component path, and the files each answer (feature) is needed for."""
    files: dict[str, str] = {}
    needs: dict[str, list[str]] = {}
    skip = skipped()
    for root in KIT_ROOTS:
        base = TEMPLATE / root
        for path in sorted([base] if base.is_file() else base.rglob("*")):
            rel = path.relative_to(TEMPLATE).as_posix()
            if not path.is_file() or path.suffix == ".jinja" or rel in skip:
                continue
            if "__pycache__" in path.parts:
                continue
            target, answers = conditions(rel.replace("{{domain}}", "{domain}"))
            for answer in answers:
                needs.setdefault(answer, []).append(target)
            files[target] = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    return files, {answer: sorted(paths) for answer, paths in sorted(needs.items())}


def render() -> str:
    files, needs = kit_files()
    return json.dumps({"files": files, "needs": needs}, indent=2, sort_keys=True) + "\n"


def main(argv: list[str]) -> int:
    text = render()
    if "--check" in argv:
        if not LOCK.is_file() or LOCK.read_text() != text:
            print("template/.kit-lock.json is out of date: mise run lock", file=sys.stderr)
            return 1
        return 0
    LOCK.write_text(text)
    print(f"{LOCK.relative_to(ROOT)}: {len(json.loads(text)['files'])} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
