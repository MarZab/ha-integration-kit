"""The kit's own CI is the template's: write the kit's .github/workflows/ from the workflows a
component gets (template/), so a fix there cannot skip the kit. Run by `mise run lock`;
`--check` (a test) fails when they differ.

    ci.yaml                 the template's, without the HACS and Windows jobs
    weekly.yaml             the template's
    codeql.yaml             the template's, rendered with a frontend (Python, TypeScript, actions)
    dependency-review.yaml  the template's

The kit's ci:* and weekly:* tasks are in tools/tasks/ci/ and tools/tasks/weekly/. Its own:
release.yaml (it tags; there is nothing to publish), docs.yaml and dependabot.yml.
"""

from __future__ import annotations

from pathlib import Path
import sys

from jinja2 import Environment

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "template" / "{% if ci_github %}.github{% endif %}" / "workflows"
OWN = ROOT / ".github" / "workflows"
HEADER = "# From ha-integration-kit: `mise run kit:update` rewrites this file.\n"
OWN_HEADER = (
    "# The workflow a component gets (template/), written by tools/own_ci.py: change it there, "
    "then\n# `mise run lock`.\n"
)
SETTINGS = "tools/kit/scripts/ci_settings.py"
HACS = "\n  # HACS's validation of the repository"
CALLED = "  workflow_call:\n"
OWN_CI_COMMENT = """
# Every ci:* task of the kit (tools/tasks/ci/), each a job of its own named as the task: the
# first job lists them (tools/kit/scripts/ci_settings.py), as in a component. The
# pull request's run is the gate of a release (release.yaml only tags)."""
SHALLOW = "        with:\n          persist-credentials: false\n"


def _own(text: str) -> str:
    assert text.startswith(HEADER), "a template workflow starts with the kit's header"
    return OWN_HEADER + text.removeprefix(HEADER).replace(SETTINGS, f"template/{SETTINGS}")


def _uses(text: str, action: str) -> str:
    """The pinned `uses:` value of an action in a workflow's text (with its version comment)."""
    return next(
        line.split("uses: ", 1)[1] for line in text.splitlines() if f"uses: {action}@" in line
    )


def ci() -> str:
    text = (TEMPLATE / "ci.yaml").read_text(encoding="utf-8")
    assert HACS in text
    text = text[: text.index(HACS)]
    # the kit's own words on top, and no workflow_call: no release workflow runs it here
    start, end = text.index("\n# Every ci:* task"), text.index("\non:\n")
    text = text[:start] + OWN_CI_COMMENT + text[end:]
    assert CALLED in text
    text = text.replace(CALLED, "")
    # the kit's tests update a component from the newest release: the task jobs need the tags
    steps = text.index("      - run: mise run setup")
    start = text.rindex(SHALLOW, 0, steps)
    text = text[:start] + SHALLOW + "          fetch-depth: 0\n" + text[start + len(SHALLOW) :]
    return _own(text)


def codeql() -> str:
    source = (TEMPLATE / "{% if codeql %}codeql.yaml{% endif %}.jinja").read_text(encoding="utf-8")
    return _own(
        Environment(keep_trailing_newline=True)
        .from_string(source)
        .render(frontend=True, codeql_pr=False)
    )


def workflows() -> dict[str, str]:
    review = (
        TEMPLATE / "{% if dependency_review %}dependency-review.yaml{% endif %}.jinja"
    ).read_text(encoding="utf-8")
    env = Environment(keep_trailing_newline=True)
    return {
        "ci.yaml": ci(),
        "weekly.yaml": _own((TEMPLATE / "weekly.yaml").read_text(encoding="utf-8")),
        "codeql.yaml": codeql(),
        "dependency-review.yaml": _own(env.from_string(review).render(dependency_review_pr=False)),
    }


def main(argv: list[str]) -> int:
    stale = []
    for name, text in workflows().items():
        path = OWN / name
        if path.is_file() and path.read_text(encoding="utf-8") == text:
            continue
        stale.append(name)
        if "--check" not in argv:
            path.write_text(text, encoding="utf-8")
    if "--check" in argv and stale:
        print(f".github/workflows/ differs from the template: {', '.join(stale)} (mise run lock)")
        return 1
    print(f".github/workflows/: {len(workflows())} from the template")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
