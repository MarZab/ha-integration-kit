"""Write template/.kit-lock.json: the template-owned files a component may not edit, their
sha256 (first 16 hex digits), and the files each feature needs (see
template/tools/kit/scripts/kitlock.py, which reads it in a component).

Usage: kit_lock.py [--check]   (--check: exit 1 when the lock is out of date, change nothing)

A .jinja file below .github/ (a workflow written differently with and without a frontend) is
listed with the digest of each rendering, joined by "|"; another one (tools/kit/AGENTS.md, a
section per feature) with "*": the file is the kit's, whatever it holds.

Kit files are the plain (non-.jinja) files below KIT_ROOTS, minus the component-owned starters
copier writes only once (_skip_if_exists in copier.yml); "{domain}" stands for the domain. A
file or folder named "{% if <answer> %}<name>{% endif %}" exists only with that answer (panel,
or a feature: database, grants, ...; frontend: the panel or cards): the lock lists the file
under "needs" for it.
"""

from __future__ import annotations

import importlib.util
import itertools
import json
from pathlib import Path
import re
import sys
import tempfile
from types import ModuleType

from jinja2 import Environment, StrictUndefined
import yaml

ROOT = Path(__file__).resolve().parents[1]

CONDITIONAL = re.compile(r"\{% if (\w+) %\}([^{}]+)\{% endif %\}")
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
    "{% if ci_github %}.github{% endif %}",
)


def _kitlock() -> ModuleType:
    """template/tools/kit/scripts/kitlock.py, which components check their kit files with (not
    put on sys.path: its folder has a release.py of its own)."""
    path = TEMPLATE / "tools" / "kit" / "scripts" / "kitlock.py"
    spec = importlib.util.spec_from_file_location("template_kitlock", path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up there
    spec.loader.exec_module(module)
    return module


# The components' digest: CRLF in a text file counts as LF.
digest = _kitlock().digest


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
            if not path.is_file() or rel in skip or "__pycache__" in path.parts:
                continue
            rendered = path.suffix == ".jinja"
            rel = rel.removesuffix(".jinja")
            target, answers = conditions(rel.replace("{{domain}}", "{domain}"))
            for answer in answers:
                needs.setdefault(answer, []).append(target)
            if not rendered:
                files[target] = digest(path)
            elif rel.startswith(GITHUB):
                files[target] = renderings(path)
            else:
                files[target] = ANY  # tools/kit/AGENTS.md: a section per feature the component has
    return files, {answer: sorted(paths) for answer, paths in sorted(needs.items())}


GITHUB = "{% if ci_github %}.github{% endif %}/"
ANY = "*"  # a kit file written for the component's features: there, with whatever it holds


def renderings(path: Path) -> str:
    """The digests of a .jinja workflow as a component gets it, for every value of the answers
    they use (a frontend; CodeQL and the dependency review on pull requests; an unknown one
    fails here), joined by "|"."""
    env = Environment(keep_trailing_newline=True, undefined=StrictUndefined)
    source = env.from_string(path.read_text(encoding="utf-8"))
    digests = []
    with tempfile.TemporaryDirectory() as tmp:
        for frontend, codeql_pr, review_pr in itertools.product((False, True), repeat=3):
            out = Path(tmp) / "rendered"
            rendered = source.render(
                frontend=frontend, codeql_pr=codeql_pr, dependency_review_pr=review_pr
            )
            out.write_text(rendered, encoding="utf-8")
            digests.append(digest(out))
    return "|".join(dict.fromkeys(digests))


def starters() -> list[str]:
    """The component-owned starter files copier writes once (_skip_if_exists), as component
    paths: "{domain}" and "{domain_dash}" stand for the domain. An update that adds a feature
    leaves the new feature's starters out (kit.py): they are a new component's first code."""
    names = {
        p.lstrip("/")
        .replace("{{domain}}", "{domain}")
        .replace("{{ domain_dash }}", "{domain_dash}")
        for p in skipped()
    }
    return sorted(names)


def render() -> str:
    files, needs = kit_files()
    lock = {"files": files, "needs": needs, "starters": starters()}
    return json.dumps(lock, indent=2, sort_keys=True) + "\n"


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
