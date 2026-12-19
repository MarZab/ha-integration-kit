"""The template's documentation: generated parts of docs/ and the agent instructions components get.

Usage: docs.py generate   the task tables (tools/docs-tasks/, not in git), the source links
                          (tools/docs-links.md, not in git) and template/tools/kit/AGENTS.md
       docs.py check      exit 1 when template/tools/kit/AGENTS.md is not what generate writes,
                          or a page links to a kit file that does not exist
       docs.py llms       after a build: site/llms.txt (an index) and site/llms-full.txt

A page's rules for agents are between <!-- agents --> and <!-- /agents --> in its source; they
go into AGENTS.md in the order of mkdocs.yml's nav, each with a link to its page on the site;
`<!-- agents feature -->` names the feature, and a page with several blocks gets one section per
block, titled by the heading above it.

Source links: every page gets tools/docs-links.md appended (pymdownx.snippets), a reference link
to GitHub for each kit file and folder, labelled as a component has it: `[_kit/websocket.py][]`,
`[frontend/src/kit/dates.ts][]`, `[tests/kit/][]`.

Task tables: each page that documents tasks includes its table from tools/docs-tasks/
(`--8<-- "tools/docs-tasks/dev.md"`), generated from the task files in template/tools/kit/.
"""

from __future__ import annotations

from pathlib import Path
import re
import sys
import tomllib
from urllib.parse import quote

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
TEMPLATE = ROOT / "template"
# A template: copier writes a component only the sections of the features it has.
AGENTS = TEMPLATE / "tools" / "kit" / "AGENTS.md.jinja"
SITE = "https://marzab.github.io/ha-integration-kit/"
REPO = "https://github.com/MarZab/ha-integration-kit/"
LINKS = ROOT / "tools" / "docs-links.md"
TASK_TABLES = ROOT / "tools" / "docs-tasks"
KIT_TASKS = TEMPLATE / "tools" / "kit"
MISE_LINE = re.compile(r"^# MISE (\w+)=(.*)$", re.M)
CONDITION = re.compile(r"\{% if (\w+) %\}([^{}]+)\{% endif %\}")
RULES = re.compile(r"<!-- agents(?: (\w+))? -->\n(.*?)<!-- /agents -->", re.S)
HEADING = re.compile(r"^## (.+)$", re.M)
SOURCE_REF = re.compile(r"\[([^\]\s]+)\]\[\]")

HEADER = """\
# Agent instructions from ha-integration-kit

<!-- Generated from the kit's documentation (docs/ in ha-integration-kit, tools/docs.py):
     `mise run kit:update` rewrites this file. -->

This repository is a Home Assistant custom integration made from ha-integration-kit. This
file is the kit's and `mise run kit:update` rewrites it. The integration's own
instructions are in `AGENTS.md` at the root, and they win when the two disagree.

It holds the rules of the kit's features this component has (`kit.toml` lists them), and only
what the code does not say by itself. The kit's source is in the repository: each module in
`custom_components/<domain>/_kit/`, `frontend/src/kit/` and `tools/kit/scripts/` starts with what
it does and how to call it, and `tests/kit/` shows each in use. Read the module before using it.

Documentation, with every rule below explained: {site} (all of it in one file:
{site}llms-full.txt).
"""

FOOTER = """\
## Before you finish

`mise run check` passes. With a change Home Assistant can see, also run `mise run hassfest`
{%- if dev %}, and
`mise run dev:install`{% if panel %} (plus `mise run dev:panel`){% endif %} against the dev Home
Assistant{% endif %}.
"""


def front_matter(text: str) -> tuple[dict[str, object], str]:
    if text.startswith("---\n"):
        head, _, body = text[4:].partition("\n---\n")
        return yaml.safe_load(head) or {}, body
    return {}, text


def nav_pages() -> list[str]:
    """The pages in mkdocs.yml's nav, in order (paths relative to docs/)."""
    nav = yaml.safe_load((ROOT / "mkdocs.yml").read_text())["nav"]
    pages: list[str] = []

    def walk(items: object) -> None:
        if isinstance(items, str):
            pages.append(items)
        elif isinstance(items, list):
            for item in items:
                walk(item)
        elif isinstance(items, dict):
            for value in items.values():
                walk(value)

    walk(nav)
    return pages


def url(page: str) -> str:
    path = page.removesuffix(".md")
    return SITE if path == "index" else f"{SITE}{path.removesuffix('/index')}/"


# --- reference pages ------------------------------------------------------------------------


def component_path(path: Path) -> tuple[str, list[str]]:
    """A template path as the component has it, and the answers it needs (panel, features)."""
    text = path.relative_to(TEMPLATE).as_posix().replace("{{domain}}", "<domain>")
    needs = []
    while match := CONDITION.search(text):
        text = text.replace(match.group(0), match.group(2), 1)
        needs.append(match.group(1))
    return text, needs


def label(path: Path) -> str:
    """A kit file or folder as a component has it, without custom_components/<domain>/."""
    text, _ = component_path(path)
    text = text.removeprefix("custom_components/<domain>/")
    return f"{text}/" if path.is_dir() else text


def source_links() -> dict[str, str]:
    """Every kit file and folder (label: its GitHub URL)."""
    links = {}
    for path in sorted(TEMPLATE.rglob("*")):
        if {"__pycache__", "node_modules"} & set(path.parts) or path == TEMPLATE:
            continue
        kind = "tree" if path.is_dir() else "blob"
        links[label(path)] = f"{REPO}{kind}/main/{quote(path.relative_to(ROOT).as_posix())}"
    return links


def links_text() -> str:
    lines = ["<!-- Generated by tools/docs.py: source links, appended to every page. -->", ""]
    lines += [f"[{name}]: {url}" for name, url in source_links().items()]
    return "\n".join(lines) + "\n"


def broken_links() -> list[str]:
    """Source links in the pages that name no kit file."""
    known = source_links()
    broken = []
    for page in nav_pages():
        source = DOCS / page
        if source.is_file():
            refs = SOURCE_REF.findall(source.read_text())
            broken += [f"{page}: {m}" for m in refs if m not in known]
    return broken


class KitTask:
    """A task file of the kit (tools/kit/dev/up is dev:up) as `mise tasks` shows it."""

    def __init__(self, path: Path) -> None:
        text, self.needs = component_path(path)
        # a folder's _default is the folder's own task (tools/kit/release/_default is release)
        self.name = ":".join(text.removeprefix("tools/kit/").removesuffix("/_default").split("/"))
        meta = {key: value for key, value in MISE_LINE.findall(path.read_text())}
        self.description = str(tomllib.loads(f"d = {meta['description']}")["d"])
        depends = tomllib.loads(f"d = {meta['depends']}")["d"] if "depends" in meta else []
        self.depends: list[str] = list(depends)

    @property
    def group(self) -> str:
        """The page whose table lists it."""
        prefix = self.name.split(":")[0]
        if prefix == "dev":
            return "dev"
        return prefix if prefix in ("frontend", "kit", "release") else "everyday"


def kit_tasks() -> list[KitTask]:
    """Every kit task: an executable file in tools/kit/ outside scripts/."""
    found = [
        KitTask(path)
        for path in KIT_TASKS.rglob("*")
        if path.is_file()
        and not {"scripts", "__pycache__"} & set(path.relative_to(KIT_TASKS).parts)
        and path.read_bytes().startswith(b"#!")
    ]
    return sorted(found, key=lambda task: task.name)


def task_table(tasks: list[KitTask]) -> str:
    """A page's tasks as a command line, one `mise run` each with its description as a comment
    (generated: tools/docs-tasks/<group>.md; the site gives code blocks a copy button)."""
    width = max(len(task.name) for task in tasks)
    lines = ["```bash"]
    for task in tasks:
        after = f" (after {', '.join(task.depends)})" if task.depends else ""
        lines.append(f"mise run {task.name:<{width}}  # {task.description}{after}")
    return "\n".join([*lines, "```"]) + "\n"


# --- agent instructions ---------------------------------------------------------------------


def commands() -> str:
    lines = [
        "## Commands",
        "",
        "Every command is a mise task (`mise tasks` lists the ones this component has); arguments",
        "after `--` go to the task.",
        "",
        "```bash",
    ]
    for task in kit_tasks():
        line = f"mise run {task.name:<16} # {task.description}"
        lines.append(only_with(task.needs, line + "\n").rstrip("\n"))
    lines += ["```", ""]
    return "\n".join(lines)


def only_with(needs: list[str], text: str) -> str:
    """`text` (ending in a newline) for a component with all of `needs` (copier's switches: a
    feature, panel, frontend, releases, ci_check, ...), as Jinja that leaves no blank line."""
    if not needs:
        return text
    return f"{{% if {' and '.join(needs)} -%}}\n{text}{{% endif -%}}\n"


def agents() -> str:
    parts = [HEADER.format(site=SITE) + "\n", commands() + "\n"]
    for page in nav_pages():
        source = DOCS / page
        if not source.is_file():
            continue
        meta, body = front_matter(source.read_text())
        blocks = list(RULES.finditer(body))
        for block in blocks:
            title, link = str(meta.get("title") or page), url(page)
            if len(blocks) > 1:
                heading = HEADING.findall(body[: block.start()])[-1]
                title = f"{title}: {heading}"
                link += "#" + re.sub(r"[^\w\- ]", "", heading.lower()).strip().replace(" ", "-")
            feature = block.group(1) or meta.get("feature")
            section = f"## {title}\n\n{block.group(2).rstrip()}\n\nMore: {link}\n\n"
            assert "{{" not in section, f"{page}: '{{{{' in an agents block is Jinja to copier"
            assert "{%" not in section, f"{page}: '{{%' in an agents block is Jinja to copier"
            parts.append(only_with([str(feature)] if feature else [], section))
    parts.append(FOOTER)
    return "".join(parts)


def generate() -> None:
    TASK_TABLES.mkdir(exist_ok=True)
    tasks = kit_tasks()
    for group in sorted({task.group for task in tasks}):
        table = task_table([task for task in tasks if task.group == group])
        (TASK_TABLES / f"{group}.md").write_text(table)
    LINKS.write_text(links_text())
    AGENTS.write_text(agents())


def llms(site: Path) -> None:
    """llms.txt: the pages with their first paragraph; llms-full.txt: every page's source."""
    index = [
        "# ha-integration-kit",
        "",
        "> Standard Home Assistant flows for custom integrations (WebSocket commands, actions, a",
        "> database, a panel, releases), kept up to date in every integration made from it.",
        "",
    ]
    full = []
    for page in nav_pages():
        source = DOCS / page
        if not source.is_file():
            continue
        meta, body = front_matter(source.read_text())
        title = str(meta.get("title") or page)
        paragraphs = [
            p.strip() for p in body.split("\n\n") if p.strip() and not p.strip().startswith("#")
        ]
        summary = " ".join(paragraphs[0].split()) if paragraphs else ""
        index.append(f"- [{title}]({url(page)}): {summary}")
        full += [f"<!-- {url(page)} -->", body.strip(), ""]
    (site / "llms.txt").write_text("\n".join(index) + "\n")
    (site / "llms-full.txt").write_text("\n".join(full))


def main(argv: list[str]) -> int:
    match argv:
        case ["generate"]:
            generate()
            print(f"tools/docs-tasks/ and {AGENTS.relative_to(ROOT)} written")
        case ["check"]:
            if not AGENTS.is_file() or AGENTS.read_text() != agents():
                print(f"{AGENTS.relative_to(ROOT)} is out of date: mise run docs", file=sys.stderr)
                return 1
            if broken := broken_links():
                print("links to no kit file: " + ", ".join(broken), file=sys.stderr)
                return 1
        case ["llms"]:
            llms(ROOT / "site")
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
