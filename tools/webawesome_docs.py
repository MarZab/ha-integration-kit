"""Prototype: the Elements, Layout, Text and Icons docs pages, Home Assistant's Web Awesome in
Home Assistant's look, built by the kit's own Web Awesome build.

Usage: webawesome_docs.py generate

Everything comes from what copier.yml's frontend_version pins, downloaded once into .cache/:
- Home Assistant's frontend source at that tag: its theme (src/resources/theme/, the --ha-* and
  --wa-* variables, light and dark), its Roboto font faces and its package.json, which names the
  @home-assistant/webawesome version it uses;
- that @home-assistant/webawesome from npm: the component references it ships (dist/skills/),
  whose examples the pages show, and its theme and utility styles;
- the home-assistant-frontend wheel: the MDI icon files Home Assistant serves (static/mdi/) and
  the Roboto fonts.

Each example becomes a small Lit element made from the panel code shown next to it, and they
are built (npm and Vite, in .cache/) with the kit's Web Awesome build
(template/tools/kit/scripts/webawesome.ts) as the integration "docs": <wa-button> is
<docs-wa-button> on the page, as <pantry-wa-button> is in pantry.

Writes docs/assets/wa/ (docs.js, icons, fonts, theme.css) and docs/frontend/elements.md,
layout.md, text.md and icons.md, all generated (.gitignore).
"""

from __future__ import annotations

import html
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import textwrap
import urllib.request
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
# KIT_DOCS_CACHE: another folder for the downloads and the npm build, e.g. in a sandbox that shares
# the repository with a machine of another platform (its node_modules would not run here).
CACHE = Path(os.environ.get("KIT_DOCS_CACHE") or ROOT / ".cache" / "webawesome-docs")
OUT = ROOT / "docs" / "assets" / "wa"
PAGES = ROOT / "docs" / "frontend"
GENERATED_PAGES = ("elements.md", "layout.md", "text.md", "icons.md")
"""The pages it writes into PAGES (ignored by git: a fresh checkout has them only after a build)."""

FRONTEND_RAW = "https://raw.githubusercontent.com/home-assistant/frontend/{tag}/{path}"
THEME_FILES = (
    "core.globals.ts",
    "main.globals.ts",
    "typography.globals.ts",
    "semantic.globals.ts",
    "color/core.globals.ts",
    "color/color.globals.ts",
    "color/semantic.globals.ts",
    "color/wa.globals.ts",
    "wa.globals.ts",
    "animations.globals.ts",
)


# Font Awesome names in Web Awesome's examples -> the MDI icons Home Assistant ships.
ICONS = {
    "bell": "mdi:bell",
    "book": "mdi:book-open-variant",
    "brain": "mdi:brain",
    "cat": "mdi:cat",
    "circle-info": "mdi:information",
    "cloud-bolt": "mdi:weather-lightning",
    "copy": "mdi:content-copy",
    "fish": "mdi:fish",
    "folder": "mdi:folder",
    "house": "mdi:home",
    "lightbulb": "mdi:lightbulb",
    "moon": "mdi:weather-night",
    "mug-hot": "mdi:coffee",
    "mug-saucer": "mdi:coffee-outline",
    "paperclip-vertical": "mdi:paperclip",
    "person-walking": "mdi:walk",
    "scissors": "mdi:content-cut",
    "star": "mdi:star",
    "trash": "mdi:delete",
    "worm": "mdi:bug",
}

# Elements that only live inside another: shown in their parent's row.
CHILDREN = {
    "accordion-item": "accordion",
    "breadcrumb-item": "breadcrumb",
    "carousel-item": "carousel",
    "dropdown-item": "dropdown",
    "option": "select",
    "radio": "radio-group",
    "step": "stepper",
    "tab": "tab-group",
    "tab-panel": "tab-group",
    "toast-item": "toast",
    "tree-item": "tree",
}

# Examples that load a page from Web Awesome's site get a local one instead.
EXAMPLE_PAGE = "../../assets/wa/example.html"
LOCAL_SRC = ("include", "zoomable-frame")

# Hand-written examples where Web Awesome's doesn't work on this page: popup's is an abstract
# box on an empty anchor, resize observer's box is wider than the column.
OVERRIDES = {
    "popup": """\
<wa-button id="popup-anchor" appearance="outlined">Living room</wa-button>
<wa-popup anchor="popup-anchor" placement="right" distance="12" arrow active>
  <div class="popup-card">3 lights on · 21.5 °C</div>
</wa-popup>
<style>
  wa-popup { --arrow-color: var(--wa-color-neutral-fill-loud); }
  .popup-card {
    padding: var(--wa-space-xs) var(--wa-space-m);
    color: var(--wa-color-neutral-on-loud);
    background: var(--wa-color-neutral-fill-loud);
    border-radius: var(--wa-border-radius-m);
  }
</style>""",
    "resize-observer": """\
<div class="resize-observer-overview">
  <wa-resize-observer>
    <div class="box"><span class="dimensions">0 &times; 0</span></div>
  </wa-resize-observer>
  <small>Drag the box's bottom-right corner to resize it.</small>
</div>
<script>
  const container = document.querySelector('.resize-observer-overview');
  const dimensions = container.querySelector('.dimensions');
  container.querySelector('wa-resize-observer').addEventListener('wa-resize', event => {
    const { width, height } = event.detail.entries[0].contentRect;
    dimensions.textContent = `${Math.round(width)} \u00d7 ${Math.round(height)}`;
  });
</script>
<style>
  .resize-observer-overview .box {
    display: flex;
    align-items: center;
    justify-content: center;
    resize: both;
    overflow: auto;
    width: 12rem;
    height: 6rem;
    min-width: 6rem;
    min-height: 4rem;
    max-width: 100%;
    border: dashed 2px var(--wa-color-surface-border);
    border-radius: var(--wa-border-radius-m);
    font-variant-numeric: tabular-nums;
  }
  .resize-observer-overview small {
    display: block;
    margin-block-start: var(--wa-space-s);
  }
</style>""",
}

# Home Assistant's own elements that are not a Web Awesome element with another look (they are
# built from one, or Web Awesome has none): their example, under the title of the Web Awesome
# element named first.
HA_EXAMPLES = {
    "ha-icon-button": (
        "button",
        """\
<ha-icon-button label="Settings" name="mdi:cog"></ha-icon-button>
<ha-icon-button label="Delete" name="mdi:delete"></ha-icon-button>
<ha-icon-button label="Edit" name="mdi:pencil" disabled></ha-icon-button>""",
    ),
    "ha-dialog": (
        "dialog",
        """\
<ha-dialog header-title="Living room" id="ha-dialog-overview">
  <p>Three lights are on and it is 21.5 °C.</p>
  <ha-dialog-footer slot="footer">
    <ha-button slot="secondaryAction" appearance="plain" data-dialog="close">Cancel</ha-button>
    <ha-button slot="primaryAction" data-dialog="close">Turn off</ha-button>
  </ha-dialog-footer>
</ha-dialog>

<ha-button appearance="filled">Open dialog</ha-button>

<script>
  const dialog = document.querySelector('#ha-dialog-overview');
  dialog.nextElementSibling.addEventListener('click', () => (dialog.open = true));
</script>""",
    ),
    "ha-adaptive-dialog": (
        "dialog",
        """\
<ha-adaptive-dialog header-title="Plum jam" id="ha-adaptive-dialog-overview">
  <p>Two jars left. A dialog on a large screen, a sheet at the bottom of a phone's.</p>
  <ha-dialog-footer slot="footer">
    <ha-button slot="primaryAction" data-dialog="close">Close</ha-button>
  </ha-dialog-footer>
</ha-adaptive-dialog>

<ha-button appearance="filled">Open adaptive dialog</ha-button>

<script>
  const adaptive = document.querySelector('#ha-adaptive-dialog-overview');
  adaptive.nextElementSibling.addEventListener('click', () => (adaptive.open = true));
</script>""",
    ),
    "ha-bottom-sheet": (
        "drawer",
        """\
<ha-bottom-sheet id="ha-bottom-sheet-overview">
  <p style="padding: 24px 24px 8px">Swipe it down to close it.</p>
</ha-bottom-sheet>

<ha-button appearance="filled">Open bottom sheet</ha-button>

<script>
  const sheet = document.querySelector('#ha-bottom-sheet-overview');
  sheet.nextElementSibling.addEventListener('click', () => (sheet.open = true));
</script>""",
    ),
    "ha-input": (
        "input",
        """\
<ha-input label="Name" value="Kitchen"></ha-input>
<ha-input label="Temperature" type="number" value="21.5" input-suffix="°C"></ha-input>
<ha-input label="Notes" hint="Shown on the card"></ha-input>""",
    ),
    "ha-select": (
        "select",
        """\
<ha-select label="Mode" id="ha-select-overview"></ha-select>

<script>
  const select = document.querySelector('#ha-select-overview');
  select.options = [
    { value: 'auto', label: 'Auto' },
    { value: 'heat', label: 'Heat' },
    { value: 'off', label: 'Off' },
  ];
  select.value = 'auto';
  select.addEventListener('selected', (e) => (select.value = e.detail.value));
</script>""",
    ),
}

LAYOUT = ("Stack", "Cluster", "Grid", "Split", "Flank", "Frame")
TEXT = ("Body", "Headings", "Captions", "Links", "Lists", "Font Size", "Font Weight", "Text Color")

SCOPE = ".ha-preview"
DARK = '[data-md-color-scheme="slate"] .ha-preview'


def icon_snippet() -> str:
    """The icon picker's panel code, as an HTML attribute value: kept in the page, not in the
    picker's script, so the build does not rename the element names it shows. MDI_NAME is the
    chosen icon's export name."""
    text = "\n".join(
        [
            'import "@home-assistant/webawesome/dist/components/icon/icon.js";',
            'import { MDI_NAME } from "@mdi/js";',
            "",
            "// in the panel element",
            "render() {",
            "  return html`",
            "    <wa-icon .path=${MDI_NAME}></wa-icon>",
            "  `;",
            "}",
        ]
    )
    return html.escape(text, quote=True).replace("\n", "&#10;")


def fetch(url: str, name: str) -> bytes:
    """A download, kept in .cache/ (pinned versions never change)."""
    path = CACHE / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"  download {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "ha-integration-kit-docs"})
        with urllib.request.urlopen(req) as r:
            path.write_bytes(r.read())
    return path.read_bytes()


def frontend_version() -> str:
    copier = yaml.safe_load((ROOT / "copier.yml").read_text())
    return str(copier["frontend_version"]["default"])


def frontend_file(tag: str, path: str) -> str:
    url = FRONTEND_RAW.format(tag=tag, path=path)
    return fetch(url, f"frontend-{tag}/{path}").decode()


# --- theme -------------------------------------------------------------------------------------


def css_blocks(ts: str) -> dict[str, str]:
    """The `export const name = css` blocks of a theme file, by name."""
    out = {}
    for m in re.finditer(r"export const (\w+) = css`(.*?)`;", ts, re.S):
        out[m.group(1)] = re.sub(r"\$\{[^}]*\}", "", m.group(2))
    return out


def declarations(css: str) -> dict[str, str]:
    """The custom properties declared in some CSS, in order (comments dropped)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"(--[\w-]+)\s*:\s*([^;]+);", css)}


def rules(css: str) -> list[tuple[str, str]]:
    """Top-level (selector, body) rules, looking inside @layer blocks."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out: list[tuple[str, str]] = []
    i = 0
    while True:
        start = css.find("{", i)
        if start < 0:
            return out
        selector = css[i:start].strip().split(";")[-1].strip()
        depth, j = 1, start + 1
        while depth:
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        body = css[start + 1 : j - 1]
        if selector.startswith("@layer") or selector.startswith("@media"):
            out += rules(body)
        else:
            out.append((selector, body))
        i = j


class Theme:
    """Home Assistant's theme variables at a frontend version: light, the dark changes, and Web
    Awesome's own defaults (light and dark) for the --wa-* variables Home Assistant leaves unset;
    with the @keyframes its theme defines."""

    def __init__(
        self,
        light: dict[str, str],
        dark: dict[str, str],
        fill_light: dict[str, str],
        fill_dark: dict[str, str],
        keyframes: list[str],
    ) -> None:
        self.light, self.dark = light, dark
        self.fill_light, self.fill_dark = fill_light, fill_dark
        self.keyframes = keyframes


def wa_package(wa_version: str) -> Path:
    """@home-assistant/webawesome from npm, unpacked in .cache/."""
    wa_pkg = CACHE / f"webawesome-{wa_version}" / "package"
    if not wa_pkg.exists():
        url = f"https://registry.npmjs.org/@home-assistant/webawesome/-/webawesome-{wa_version}.tgz"
        data = fetch(url, f"webawesome-{wa_version}.tgz")
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(wa_pkg.parent, filter="data")
    return wa_pkg


def read_theme(tag: str, wa: Path) -> Theme:
    """Home Assistant's theme at frontend `tag`, with Web Awesome's defaults from `wa`."""
    light: dict[str, str] = {}
    dark: dict[str, str] = {}
    extra = []
    for name in THEME_FILES:
        for block, css in css_blocks(frontend_file(tag, f"src/resources/theme/{name}")).items():
            if "@keyframes" in css:
                extra.append(css)
                continue
            (dark if block.startswith("dark") else light).update(declarations(css))
    ha_set = set(light) | set(dark)

    # Web Awesome's default theme, palette and variants: light, dark and shared declarations.
    styles = wa / "dist-cdn" / "styles"
    wa_light: dict[str, str] = {}
    wa_dark: dict[str, str] = {}
    for path in (
        styles / "color" / "palettes" / "default.css",
        *sorted((styles / "color" / "variants").glob("*.css")),
        styles / "themes" / "default.css",
    ):
        for selector, body in rules(path.read_text()):
            decls = declarations(body)
            first = selector.split(",")[0].strip()
            if first in (".wa-invert", ".wa-dark"):
                wa_dark.update(decls)
            else:
                wa_light.update(decls)
    fill_light = {k: v for k, v in wa_light.items() if k.startswith("--wa-") and k not in ha_set}
    fill_dark = {k: v for k, v in wa_dark.items() if k.startswith("--wa-") and k not in ha_set}
    return Theme(light, dark, fill_light, fill_dark, extra)


def theme_css(tag: str, wa: Path) -> str:
    """Home Assistant's theme scoped to .ha-preview (dark under the site's dark scheme), and
    Web Awesome's own defaults for the --wa-* variables Home Assistant leaves unset."""
    theme = read_theme(tag, wa)
    light, dark, fill_light, fill_dark = theme.light, theme.dark, theme.fill_light, theme.fill_dark
    extra = theme.keyframes

    def block(selector: str, *groups: dict[str, str]) -> str:
        lines = [f"  {k}: {v};" for g in groups for k, v in g.items()]
        return selector + " {\n" + "\n".join(lines) + "\n}\n"

    fonts = frontend_file(tag, "src/resources/roboto.ts")
    fonts = re.search(r"css`(.*?)`;", fonts, re.S).group(1)  # type: ignore[union-attr]
    fonts = re.sub(r"\$\{unsafeCSS\(__STATIC_PATH__\)\}", "", fonts)
    return "\n".join(
        [
            "/* Generated by tools/webawesome_docs.py from Home Assistant frontend "
            f"{tag} (Apache-2.0) and @home-assistant/webawesome (MIT). */",
            fonts,
            *extra,
            "/* Web Awesome's defaults for what Home Assistant leaves unset, "
            "then Home Assistant's. */",
            block(f"{SCOPE}, .wa-docs-meta", fill_light, light),
            block(f'{DARK}, [data-md-color-scheme="slate"] .wa-docs-meta', fill_dark, dark),
            f"{SCOPE} {{ color-scheme: light; background: var(--primary-background-color);"
            " color: var(--primary-text-color); font-family: var(--ha-font-family-body);"
            " font-size: var(--ha-font-size-m); line-height: var(--ha-line-height-normal);"
            " padding: var(--ha-space-4); border-radius: var(--ha-border-radius-lg); }",
            f"{DARK} {{ color-scheme: dark; }}",
        ]
    )


# --- examples ----------------------------------------------------------------------------------


def examples(md: str) -> list[str]:
    return re.findall(r"```html\n(.*?)```", md, re.S)


def with_mdi(example: str) -> tuple[str, list[str]]:
    """The example with Home Assistant's icons; the Font Awesome names it has no MDI icon for."""
    missing: list[str] = []

    def icon(m: re.Match[str]) -> str:
        tag = m.group(0)
        if "library=" in tag:
            return tag
        name = re.search(r'\bname="([^"]+)"', tag)
        if name and not name.group(1).startswith("mdi:"):
            if name.group(1) in ICONS:
                tag = tag.replace(name.group(0), f'name="{ICONS[name.group(1)]}"')
            else:
                missing.append(name.group(1))
        return re.sub(r'\s(variant|family)="[^"]*"', "", tag)

    return re.sub(r"<wa-icon\b[^>]*>", icon, example), missing


PACKAGE = "@home-assistant/webawesome/dist"
DOMAIN = "docs"  # the docs build as an integration: <wa-button> is <docs-wa-button> on the page
TEMPLATE_PLUGIN = (
    ROOT / "template" / "tools" / "kit" / "scripts" / "{% if frontend %}webawesome.ts{% endif %}"
)
TEMPLATE_ICON = (
    ROOT / "template" / "{% if frontend %}frontend{% endif %}" / "src" / "kit" / "wa-icon.ts"
)
TEMPLATE_HA = ROOT / "template" / "{% if frontend %}frontend{% endif %}" / "src" / "kit" / "ha"
BUILD = CACHE / "build"


def ha_kit() -> dict[str, str]:
    """The kit's Home Assistant elements that extend a Web Awesome one, as their copied file's
    header says: the Web Awesome element (button) -> name (ha-button)."""
    out = {}
    for path in sorted(TEMPLATE_HA.glob("*.ts")):
        lines = re.findall(r"^// ?(.*)$", path.read_text().split("\n\n", 1)[0], re.M)
        base = re.search(r"It extends Web Awesome's <wa-([\w-]+)>", " ".join(lines))
        if base:
            out[base.group(1)] = f"ha-{path.stem}"
    return out


def ha_modules() -> dict[str, str]:
    """Every element the kit carries (ha-button) -> its module on the docs page."""
    return {f"ha-{p.stem}": f"./kit/ha/{p.stem}.js" for p in sorted(TEMPLATE_HA.glob("*.ts"))}


def as_ha(example: str, ha: dict[str, str]) -> str:
    """An example with the kit's Home Assistant elements in place of Web Awesome's."""
    for base in sorted(ha, key=len, reverse=True):
        name = re.escape(f"wa-{base}")
        example = re.sub(rf"(?<![-.\w]){name}(?![-\w])", ha[base], example)
    return example


# The stylesheets and script in the pages' head, relative to the Markdown file (docs/frontend/):
# the docs build rewrites them for the page's own folder (frontend/<page>/). Escaped example code
# (EXAMPLE_PAGE) is not rewritten, so that one is relative to the page.
ASSETS = "../assets/wa"


def wa(name: str) -> str:
    """An element's name on the built page: wa-button is docs-wa-button."""
    return f"{DOMAIN}-wa-{name}"


def docs_icon(url: str, key: str) -> str:
    """A link to Web Awesome's docs, as an icon with a tooltip."""
    return (
        f'<span class="wa-docs-meta"><a id="docs-{key}" href="{url}">'
        f'<{wa("icon")} data-mdi="mdiBookOpenVariant" label="Web Awesome\'s docs"></{wa("icon")}>'
        f'</a><{wa("tooltip")} for="docs-{key}">Web Awesome\'s docs</{wa("tooltip")}></span>'
    )


def own_icon(key: str) -> str:
    """The mark of the kit's Home Assistant version of an element, with a tooltip."""
    tip = "Home Assistant's own element, as Home Assistant makes it"
    return (
        f'<span class="wa-docs-meta"><span id="own-{key}" tabindex="0">'
        f'<{wa("icon")} data-mdi="mdiHomeAssistant" label="{tip}"></{wa("icon")}></span>'
        f'<{wa("tooltip")} for="own-{key}">{tip}</{wa("tooltip")}></span>'
    )


def mdi_export(name: str) -> str:
    """mdi:baby-bottle's export in @mdi/js: mdiBabyBottle."""
    return "mdi" + "".join(part[:1].upper() + part[1:] for part in name.split("-"))


# A script that is code (no type, or a module); others (text/markdown) are content.
CODE_SCRIPT = re.compile(r"<script(?:\s+type=\"module\")?\s*>(.*?)</script>", re.S)


class Example:
    """One example as a panel writes it: imports, template, styles and its script."""

    def __init__(self, example: str, modules: dict[str, str], stylesheet: str = "") -> None:
        tags = list(dict.fromkeys(re.findall(r"<((?:wa|ha)-[a-z][a-z0-9-]*)", example)))
        self.imports = [modules[t] for t in tags if t in modules]
        self.stylesheet = stylesheet
        self.styles = textwrap.dedent(
            "\n".join(re.findall(r"<style>\n?(.*?)</style>", example, re.S))
        ).strip()
        self.script = textwrap.dedent("\n".join(m.group(1) for m in CODE_SCRIPT.finditer(example)))
        markup = CODE_SCRIPT.sub("", re.sub(r"<style>.*?</style>", "", example, flags=re.S))
        markup = "\n".join(line for line in markup.strip().splitlines() if line.strip())
        # escaped for a template literal, before the icon bindings go in
        markup = markup.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")
        self.icons: list[str] = []

        def icon(m: re.Match[str]) -> str:
            name = mdi_export(m.group(1))
            self.icons.append(name)
            return f".path=${{{name}}}"

        self.markup = re.sub(r'\bname="mdi:([a-z0-9-]+)"', icon, markup)

    def panel(self) -> str:
        """The code shown next to the example."""
        out = [f'import "{i}";' for i in self.imports]
        if self.stylesheet:
            out.append(
                f'import {self.stylesheet} from "{PACKAGE}/styles/utilities/{self.stylesheet}'
                '.css.js";'
            )
        if self.icons:
            out.append(f'import {{ {", ".join(dict.fromkeys(self.icons))} }} from "@mdi/js";')
        out += ["", "// in the panel element", "render() {", "  return html`"]
        out += [f"    {line}" for line in self.markup.splitlines()]
        out += ["  `;", "}"]
        # the panel's own styles first: KitPanel.styles sets the page up
        sheet = [self.stylesheet] if self.stylesheet else []
        if self.styles:
            sheet.append("css`\n" + textwrap.indent(self.styles, "    ") + "\n  `")
        if sheet:
            sheet.insert(0, "KitPanel.styles")
            out += ["", f"static styles = [{', '.join(sheet)}];"]
        if self.script:
            out += ["", "firstUpdated() {", textwrap.indent(self.script.strip(), "  "), "}"]
        return "\n".join(out).replace("\\`", "`").replace("\\${", "${").replace("\\\\", "\\")

    def element(self, tag: str) -> str:
        """The docs page's element for the example: the same template, styles and script, in
        the page's own DOM (scripts look things up with document.querySelector)."""
        styles = self.styles.replace("`", "\\`")
        lines = [
            f"customElements.define({json.dumps(tag)}, class extends Example {{",
            f"  static sheet = css`{styles}`;" if styles else "",
            "  render() {",
            f"    return html`{self.markup}`;",
            "  }",
        ]
        if self.script:
            lines += [
                "  async firstUpdated() {",
                textwrap.indent(self.script.strip(), "    "),
                "  }",
            ]
        lines.append("});")
        return "\n".join(line for line in lines if line)


def tile(
    title: str, anchor: str, ex: Example, names: str = "Code", mark: str = "", kind: str = ""
) -> str:
    """An example in a page's grid: its title, preview and names; its code opens in a dialog
    (assets/source.js). Its element is docs-example-<anchor>."""
    tag = f"docs-example-{anchor}"
    code = html.escape(ex.panel())
    return (
        f'<div class="wa-docs-tile" id="{anchor}">\n'
        '<div class="wa-docs-tile-head">'
        f'<span class="wa-docs-tile-title">{title}</span>{mark}</div>\n'
        f'<div class="ha-preview wa-docs-tile-preview{kind}"><{tag}></{tag}></div>\n'
        f'<button type="button" class="wa-docs-show">{names}</button>\n'
        f'<dialog class="wa-docs-dialog" aria-label="{title}: the code">\n'
        f'<div class="wa-docs-dialog-head"><span>{title} {names}</span>'
        '<button type="button" class="wa-docs-close" aria-label="Close">&times;</button></div>\n'
        f'<pre class="wa-docs-code"><code>{code}</code></pre>\n'
        "</dialog>\n"
        "</div>\n"
    )


def section(md: str, heading: str) -> str | None:
    """The first html example after `## heading`."""
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", md, re.S | re.M)
    if not m:
        return None
    found = examples(m.group(1))
    if found:
        return found[0]
    # a table of classes instead (the text utilities): one sample line per class
    classes = re.findall(r"^\| \\`(wa-[\w-]+)\\` \|", m.group(1), re.M)
    if not classes:
        return None
    if heading == "Lists":
        rooms = "".join(f"<li>{r}</li>" for r in ("Kitchen", "Living room", "Bedroom"))
        return "\n".join(f'<ul class="{c}">{rooms}</ul>' for c in classes)
    tag = "a" if heading == "Links" else "div"
    href = ' href="#"' if tag == "a" else ""
    return "\n".join(f'<{tag} class="{c}"{href}>{c}: Living room lights</{tag}>' for c in classes)


def head(title: str, intro: list[str]) -> list[str]:
    return [
        f"# {title}",
        "",
        *intro,
        f'<link rel="stylesheet" href="{ASSETS}/theme.css">',
        f'<link rel="stylesheet" href="{ASSETS}/webawesome/styles/utilities.css">',
        f'<link rel="stylesheet" href="{ASSETS}/elements.css">',
        f'<script type="module" src="{ASSETS}/docs.js"></script>',
        "",
    ]


def pages(
    wa_pkg: Path, mdi_names: set[str], tag: str, wa_version: str
) -> tuple[dict[str, str], list[Example], list[str], list[str]]:
    """The four pages, the examples (in page order, for the build) and any missing icons."""
    refs = wa_pkg / "dist" / "skills" / "webawesome" / "references"
    manifest = json.loads((wa_pkg / "dist" / "custom-elements.json").read_text())
    modules = {
        d["tagName"]: f"{PACKAGE}/{mod['path']}"
        for mod in manifest["modules"]
        for d in mod.get("declarations", [])
        if d.get("tagName")
    }
    ha = ha_kit()
    modules |= ha_modules()
    missing: list[str] = []
    found_examples: list[Example] = []
    tags: list[str] = []

    def add(ex: Example, anchor: str) -> Example:
        found_examples.append(ex)
        tags.append(f"docs-example-{anchor}")
        return ex

    elements = head(
        "Elements",
        [
            "The building blocks for a panel, as they look in Home Assistant. Select an "
            "element's name for the code for your panel. How names and imports work: "
            "[the panel](panel.md#web-awesome-elements).",
            "",
        ],
    )
    children_of = {c: p for c, p in CHILDREN.items() if c in ha and p in ha}
    elements.append('<div class="wa-docs-grid">')
    for path in sorted((refs / "components").glob("*.md")):
        md = path.read_text()
        name = path.stem
        title = re.search(r"^# (.+)$", md, re.M)
        found = examples(md)
        if name in CHILDREN or not found:
            continue
        pick = OVERRIDES.get(name) or next((e for e in found if "<script" not in e), found[0])
        if name in LOCAL_SRC:
            pick = re.sub(r'\bsrc="[^"]*"', f'src="{EXAMPLE_PAGE}"', pick)
        pick, miss = with_mdi(pick)
        missing += miss
        heading = title.group(1) if title else name
        docs = docs_icon(f"https://webawesome.com/docs/components/{name}", name)
        children = [c for c, parent in CHILDREN.items() if parent == name]
        # Home Assistant's own first, then Web Awesome's, under one title
        own = []
        if name in ha:
            ha_tag = ha[name]
            kids = [ha[c] for c, p in children_of.items() if p == name]
            own.append((ha_tag, kids, as_ha(pick, ha)))
        for ha_tag, (under, example) in HA_EXAMPLES.items():
            if under == name:
                kids = [t for t in ha_modules() if t != ha_tag and re.search(rf"<{t}\b", example)]
                kids = [t for t in kids if t.startswith(f"{ha_tag}-")]
                example, miss = with_mdi(example)
                missing += miss
                own.append((ha_tag, kids, example))
        for ha_tag, kids, example in own:
            names = f"<code>&lt;{ha_tag}&gt;</code>" + "".join(
                f" <code>&lt;{k}&gt;</code>" for k in kids
            )
            ex = add(Example(example, modules), ha_tag)
            elements.append(tile(heading, ha_tag, ex, names, own_icon(ha_tag)))
        anchor = f"wa-{name}" if own else name
        names = f"<code>&lt;wa-{name}&gt;</code>" + "".join(
            f" <code>&lt;wa-{c}&gt;</code>" for c in children
        )
        ex = add(Example(pick, modules), anchor)
        elements.append(tile(heading, anchor, ex, names, docs))

    elements.append("</div>")
    out = {"elements": "\n".join(elements)}
    for file, names, intro in (
        (
            "layout",
            LAYOUT,
            "Classes that arrange things in rows, columns and grids with Home Assistant's "
            "spacing. Home Assistant's own screens don't use them; your panel can, by adding "
            "the stylesheet to its styles. Select Code for an example's code.",
        ),
        (
            "text",
            TEXT,
            "Classes for text sizes, weights and colours on Home Assistant's type scale. Like "
            "the layout classes, a panel adds the stylesheet to its styles to use them. Select "
            "Code for an example's code.",
        ),
    ):
        title = file.capitalize()
        lines = head(title, [intro, ""])
        lines.append('<div class="wa-docs-grid">')
        md = (refs / "utilities" / f"{file}.md").read_text()
        for name in names:
            example = section(md, name)
            if example:
                example, miss = with_mdi(example)
                missing += miss
                anchor = f"{file}-{name.lower().replace(' ', '-')}"
                ex = add(Example(example, modules, stylesheet=file), anchor)
                kind = " wa-docs-layout" if file == "layout" else ""
                lines.append(tile(name, anchor, ex, kind=kind))
        lines.append("</div>")
        out[file] = "\n".join(lines)

    out["icons"] = "\n".join(
        [
            *head(
                "Icons",
                [
                    f"The {len(mdi_names)} MDI icons, the set Home Assistant uses, searchable by "
                    "name and keyword. Select one to see the code for your panel: a panel "
                    "imports the icons it uses from `@mdi/js`, so only those are shipped.",
                    "",
                ],
            ),
            '<div class="wa-docs-icons">\n'
            '<div class="wa-docs-icon-snippet">\n'
            f'<div class="ha-preview wa-docs-icon-chosen"><{wa("icon")}></{wa("icon")}>'
            "<span></span></div>\n"
            '<pre class="wa-docs-code"><code id="wa-docs-icon-code" '
            f'data-template="{icon_snippet()}"></code></pre>\n'
            "</div>\n"
            '<div class="ha-preview">\n'
            '<input type="search" class="wa-docs-icon-search" placeholder="Search icons">\n'
            '<p class="wa-docs-icon-count"></p>\n'
            '<div class="wa-docs-icon-grid"></div>\n'
            '<div class="wa-docs-icon-pages">'
            f'<{wa("button")} class="wa-docs-icon-prev" size="s">Previous</{wa("button")}>'
            '<span class="wa-docs-icon-page"></span>'
            f'<{wa("button")} class="wa-docs-icon-next" size="s">Next</{wa("button")}></div>\n'
            "</div>\n"
            "</div>",
            "",
        ]
    )
    return out, found_examples, tags, missing


DOCS_TS_START = """\
// Generated by tools/webawesome_docs.py: the docs pages' examples, built by the kit's own Web
// Awesome build (tools/kit/scripts/webawesome.ts) with "docs" as the integration, so every
// <wa-button> here is <docs-wa-button> on the page. Each example is an element of its own,
// made from the code shown next to it.
import { css, type CSSResult, html, LitElement } from "lit";
import { mdiBookOpenVariant, mdiHomeAssistant } from "@mdi/js";
import "@home-assistant/webawesome/dist/components/button/button.js";
import "@home-assistant/webawesome/dist/components/icon/icon.js";
import "@home-assistant/webawesome/dist/components/tooltip/tooltip.js";
"""

DOCS_TS_BASE = """
/** An example, in the page's own DOM; its styles are added to the page once. */
class Example extends LitElement {
  static sheet?: CSSResult;
  createRenderRoot() {
    const sheet = (this.constructor as typeof Example).sheet?.styleSheet;
    if (sheet && !document.adoptedStyleSheets.includes(sheet)) {
      document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
    }
    return this;
  }
}
"""

DOCS_TS_END = """
// The icons in the page's own markup (the docs and Home Assistant marks)
const MARKS: Record<string, string> = { mdiBookOpenVariant, mdiHomeAssistant };
type Icon = HTMLElement & { path?: string };
for (const icon of document.querySelectorAll<Icon>("wa-icon[data-mdi]")) {
  icon.path = MARKS[icon.dataset.mdi ?? ""];
}

// The icon search: Home Assistant's MDI files, so every icon can be shown without bundling it.
const base = new URL(".", import.meta.url);
const meta = fetch(new URL("mdi/iconMetadata.json", base)).then((r) => r.json());
const chunks: Record<string, Promise<Record<string, string>>> = {};

async function mdiPath(name: string): Promise<string | undefined> {
  const { parts } = (await meta) as { parts: { start?: string; file: string }[] };
  let file = parts[0].file;
  for (const part of parts) {
    if (part.start !== undefined && name < part.start) break;
    file = part.file;
  }
  chunks[file] ??= fetch(new URL(`mdi/${file}.json`, base)).then((r) => r.json());
  return (await chunks[file])[name];
}

const box = document.querySelector<HTMLElement>(".wa-docs-icons");
if (box) {
  const list: { name: string; keywords?: string[] }[] = await fetch(
    new URL("mdi/iconList.json", base),
  ).then((r) => r.json());
  const input = box.querySelector("input")!;
  const grid = box.querySelector<HTMLElement>(".wa-docs-icon-grid")!;
  const count = box.querySelector<HTMLElement>(".wa-docs-icon-count")!;
  const pages = box.querySelector<HTMLElement>(".wa-docs-icon-page")!;
  const prev = box.querySelector<HTMLElement & { disabled: boolean }>(".wa-docs-icon-prev")!;
  const next = box.querySelector<HTMLElement & { disabled: boolean }>(".wa-docs-icon-next")!;
  const chosen = box.querySelector<HTMLElement>(".wa-docs-icon-chosen")!;
  const code = box.querySelector<HTMLElement>("#wa-docs-icon-code")!;
  const PER_PAGE = 40;
  const exportName = (n: string) =>
    "mdi" + n.split("-").map((p) => p[0].toUpperCase() + p.slice(1)).join("");
  let hits = list;
  let page = 0;
  let selected = "";
  const select = async (n: string) => {
    selected = n;
    const name = exportName(n);
    chosen.querySelector("span")!.textContent = name;
    // the panel code is text in the page (data-template), not in this bundle: the build would
    // rename its element names
    code.textContent = code.dataset.template!.replaceAll("MDI_NAME", name);
    for (const b of grid.children) {
      b.setAttribute("aria-pressed", String((b as HTMLElement).dataset.name === n));
    }
    chosen.querySelector<Icon>("wa-icon")!.path = await mdiPath(n);
  };
  const draw = () => {
    const last = Math.max(0, Math.ceil(hits.length / PER_PAGE) - 1);
    page = Math.min(Math.max(page, 0), last);
    count.textContent = `${hits.length} icons`;
    pages.textContent = `${page + 1} / ${last + 1}`;
    prev.disabled = page === 0;
    next.disabled = page === last;
    grid.replaceChildren(
      ...hits.slice(page * PER_PAGE, (page + 1) * PER_PAGE).map((i) => {
        const b = document.createElement("button");
        b.className = "wa-docs-icon";
        b.dataset.name = i.name;
        b.setAttribute("aria-pressed", String(i.name === selected));
        const icon = document.createElement("wa-icon") as Icon;
        const label = document.createElement("span");
        label.textContent = exportName(i.name);
        b.append(icon, label);
        void mdiPath(i.name).then((d) => (icon.path = d));
        b.addEventListener("click", () => void select(i.name));
        return b;
      }),
    );
  };
  const search = () => {
    const q = input.value.trim().toLowerCase();
    hits = list.filter(
      (i) => !q || i.name.includes(q) || (i.keywords ?? []).some((k) => k.includes(q)),
    );
    page = 0;
    draw();
    if (hits.length && !hits.some((i) => i.name === selected)) void select(hits[0].name);
  };
  prev.addEventListener("click", () => {
    page -= 1;
    draw();
  });
  next.addEventListener("click", () => {
    page += 1;
    draw();
  });
  let timer: ReturnType<typeof setTimeout>;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(search, 150);
  });
  search();
}
"""


def docs_ts(examples_: list[Example], tags: list[str]) -> str:
    imports = sorted({i for ex in examples_ for i in ex.imports})
    icons = sorted(
        {i for ex in examples_ for i in ex.icons} - {"mdiBookOpenVariant", "mdiHomeAssistant"}
    )
    out = [DOCS_TS_START]
    out += [f'import "{i}";' for i in imports]
    if icons:
        out.append(f'import {{ {", ".join(icons)} }} from "@mdi/js";')
    out.append(DOCS_TS_BASE)
    out += [ex.element(tag) for ex, tag in zip(examples_, tags, strict=True)]
    out.append(DOCS_TS_END)
    return "\n".join(out)


VITE_CONFIG = """\
// Generated by tools/webawesome_docs.py: the docs pages' build, with the kit's Web Awesome build.
import { resolve } from "node:path";
import { defineConfig } from "vite";
import { webAwesome } from "./webawesome.ts";

const root = import.meta.dirname;
export default defineConfig({
  root: resolve(root, "frontend"),
  logLevel: "warn",
  plugins: [webAwesome(root, "docs")],
  build: {
    outDir: process.env.DOCS_OUT,
    emptyOutDir: false,
    target: "es2022",
    minify: true,
    lib: {
      entry: resolve(root, "frontend/src/docs.ts"),
      formats: ["es"],
      fileName: () => "docs.js",
    },
    rolldownOptions: { output: { chunkFileNames: "chunks/[name]-[hash].js" } },
  },
});
"""


# The docs build's install: no package's install scripts run (nothing it uses needs one).
NPM_INSTALL = ["npm", "install", "--no-audit", "--no-fund", "--ignore-scripts"]


def exact(spec: str) -> str:
    """The version a package.json range starts at (^3.3.3, ~3.3.3: 3.3.3): the docs build
    installs that one, not whatever is newest when it runs."""
    version = spec.lstrip("^~")
    if not re.fullmatch(r"\d+\.\d+\.\d+(-[\w.]+)?", version):
        raise SystemExit(f"package.json: {spec!r} is not a version or ^/~ of one")
    return version


def docs_package(wa_version: str, mdi_version: str) -> dict[str, object]:
    """The docs build's package.json: the template's dependencies (and its vite) at the exact
    versions it names, with the Web Awesome and MDI versions Home Assistant's frontend uses."""
    template = json.loads(
        (ROOT / "template" / "{% if frontend %}package.json{% endif %}.jinja")
        .read_text()
        .replace("{{ domain | replace('_', '-') }}", "docs")
        .replace("{{ name }}", "docs")
    )
    dependencies = template["dependencies"] | {
        "@home-assistant/webawesome": wa_version,
        "@mdi/js": mdi_version,
        "vite": template["devDependencies"]["vite"],
    }
    return {
        "name": "ha-integration-kit-docs",
        "private": True,
        "type": "module",
        "dependencies": {name: exact(spec) for name, spec in sorted(dependencies.items())},
    }


def build_docs_js(source: str, wa_version: str, mdi_version: str) -> None:
    """docs.js: the examples built with the kit's Web Awesome build, as a panel would be."""
    (BUILD / "frontend" / "src" / "kit").mkdir(parents=True, exist_ok=True)
    text = json.dumps(docs_package(wa_version, mdi_version), indent=2)
    if not (BUILD / "package.json").exists() or (BUILD / "package.json").read_text() != text:
        (BUILD / "package.json").write_text(text)
        subprocess.run(NPM_INSTALL, cwd=BUILD, check=True)
    shutil.copy(TEMPLATE_PLUGIN, BUILD / "webawesome.ts")
    shutil.copy(TEMPLATE_ICON, BUILD / "frontend" / "src" / "kit" / "wa-icon.ts")
    shutil.rmtree(BUILD / "frontend" / "src" / "kit" / "ha", ignore_errors=True)
    shutil.copytree(TEMPLATE_HA, BUILD / "frontend" / "src" / "kit" / "ha")
    (BUILD / "frontend" / "src" / "docs.ts").write_text(source)
    (BUILD / "vite.config.ts").write_text(VITE_CONFIG)
    # as in a component (its tsconfig.json): Home Assistant's elements declare fields that their
    # decorators turn into accessors, which class fields defined on the instance would hide
    (BUILD / "tsconfig.json").write_text(
        json.dumps({"compilerOptions": {"target": "ES2022", "useDefineForClassFields": False}})
    )
    subprocess.run(
        ["npx", "vite", "build"], cwd=BUILD, check=True, env=os.environ | {"DOCS_OUT": str(OUT)}
    )


ELEMENTS_CSS = """\
/* Generated by tools/webawesome_docs.py: the Elements pages' layout. */
.wa-docs-code { margin: 0; max-height: 24rem; overflow: auto; font-size: 0.7rem; }
.wa-docs-code code { white-space: pre; }
.wa-docs-meta { display: inline-flex; vertical-align: middle; margin-left: 0.4rem;
  font-size: 1.1rem; color: var(--md-default-fg-color--light); }
.wa-docs-meta a { display: inline-flex; color: inherit; }
.wa-docs-meta a:hover { color: var(--md-accent-fg-color); }
.wa-docs-meta > span { display: inline-flex; }
.wa-docs-icon[aria-pressed="true"] { background: var(--ha-color-fill-primary-normal-resting);
  color: var(--ha-color-on-primary-normal); }
.wa-docs-icons { display: flex; flex-direction: column; gap: 1rem; }
.wa-docs-icon-snippet { display: grid; grid-template-columns: minmax(12rem, 1fr) minmax(0, 2fr);
  gap: 1rem; align-items: stretch; }
@media (max-width: 700px) { .wa-docs-icon-snippet { grid-template-columns: minmax(0, 1fr); } }
.wa-docs-icon-snippet .wa-docs-code { margin: 0; height: 100%; }
.wa-docs-icon-chosen { display: flex; flex-direction: column; justify-content: center;
  align-items: center; gap: 0.5rem; font-family: monospace; }
.wa-docs-icon-chosen docs-wa-icon { font-size: 3rem; }
.wa-docs-icon-search { width: 100%; padding: 0.5rem; font: inherit; color: inherit;
  background: var(--card-background-color); border: 1px solid var(--divider-color);
  border-radius: var(--ha-border-radius-md); }
.wa-docs-icon-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(7rem, 1fr));
  gap: 0.25rem; }
.wa-docs-icon { display: flex; flex-direction: column; align-items: center; gap: 0.25rem;
  padding: 0.5rem 0.25rem; font: inherit; font-size: 0.65rem; color: inherit; cursor: pointer;
  background: none; border: 0; border-radius: var(--ha-border-radius-md); overflow-wrap: anywhere; }
.wa-docs-icon:hover { background: var(--secondary-background-color); }
.wa-docs-icon docs-wa-icon { font-size: 1.5rem; }
.wa-docs-icon-pages { display: flex; align-items: center; justify-content: center; gap: 1rem;
  margin-top: 0.5rem; }
/* the Elements page: a grid of tiles, the code in a dialog */
.wa-docs-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(10rem, 1fr));
  gap: 0.75rem; margin: 1rem 0; }
.wa-docs-tile { display: flex; flex-direction: column; min-width: 0;
  border: 1px solid var(--md-default-fg-color--lightest); border-radius: 0.4rem;
  overflow: hidden; scroll-margin-top: 4rem; }
.wa-docs-tile:target { outline: 2px solid var(--md-accent-fg-color); }
.wa-docs-tile-head { display: flex; align-items: center; justify-content: space-between;
  padding: 0.4rem 0.6rem; font-size: 0.7rem; font-weight: 600; }
.wa-docs-tile-head .wa-docs-meta { font-size: 0.9rem; }
.wa-docs-tile-preview { flex: 1; min-height: 5rem; max-height: 10rem; overflow: auto;
  padding: 0.75rem; display: flex; flex-direction: column; justify-content: center; }
.wa-docs-show { padding: 0.35rem 0.6rem; font: inherit; font-size: 0.6rem; text-align: left;
  color: var(--md-default-fg-color--light); background: var(--md-code-bg-color); border: 0;
  border-top: 1px solid var(--md-default-fg-color--lightest); cursor: pointer; }
.wa-docs-show:hover { color: var(--md-accent-fg-color); }
.wa-docs-show code { background: none; padding: 0; }
.wa-docs-dialog { width: min(48rem, 92vw); max-height: 86vh; padding: 0; border: 0;
  border-radius: 0.4rem; background: var(--md-default-bg-color); color: var(--md-default-fg-color);
  box-shadow: var(--md-shadow-z3); }
.wa-docs-dialog::backdrop { background: rgb(0 0 0 / 55%); }
.wa-docs-dialog-head { display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem 0.75rem;
  font-size: 0.7rem; font-weight: 600; }
.wa-docs-dialog-head span { flex: 1; }
.wa-docs-dialog-head button { font: inherit; font-size: 0.65rem; color: inherit; cursor: pointer;
  background: none; border: 1px solid var(--md-default-fg-color--lightest); border-radius: 0.2rem;
  padding: 0.15rem 0.5rem; }
.wa-docs-dialog .wa-docs-code { max-height: 70vh; border-radius: 0; }
/* layout examples use empty boxes: make them visible */
.wa-docs-layout :is(div, span):empty { min-height: 2.5rem; min-width: 2.5rem;
  background: var(--ha-color-fill-primary-normal-resting);
  border: 1px solid var(--ha-color-border-primary-quiet);
  border-radius: var(--ha-border-radius-md); }
"""

EXAMPLE_HTML = """\
<!doctype html>
<meta charset="utf-8">
<link rel="stylesheet" href="theme.css">
<body class="ha-preview" style="margin: 0">
<h3 style="margin-top: 0">Living room</h3>
<p>A page of its own, loaded by the example: three lights on, 21.5 °C, the blinds half open.</p>
</body>
"""


def generate() -> int:
    tag = frontend_version()
    package = json.loads(frontend_file(tag, "package.json"))
    wa_version = package["dependencies"]["@home-assistant/webawesome"]
    mdi_version = package["dependencies"]["@mdi/js"]
    print(f"Home Assistant frontend {tag}, @home-assistant/webawesome {wa_version}")

    # @home-assistant/webawesome from npm: its theme files and examples
    wa_pkg = wa_package(wa_version)

    # the frontend wheel: icons and fonts
    wheel_dir = CACHE / f"frontend-{tag}-static"
    if not wheel_dir.exists():
        info = json.loads(
            fetch(f"https://pypi.org/pypi/home-assistant-frontend/{tag}/json", f"pypi-{tag}.json")
        )
        url = next(u["url"] for u in info["urls"] if u["filename"].endswith(".whl"))
        data = fetch(url, f"home_assistant_frontend-{tag}.whl")
        with zipfile.ZipFile(io.BytesIO(data)) as whl:
            for item in whl.namelist():
                for want in ("hass_frontend/static/mdi/", "hass_frontend/static/fonts/roboto/"):
                    if item.startswith(want) and item.endswith((".json", ".woff2")):
                        target = wheel_dir / item[len("hass_frontend/static/") :]
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(whl.read(item))

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    shutil.copytree(wa_pkg / "dist-cdn" / "styles", OUT / "webawesome" / "styles")
    shutil.copytree(wheel_dir / "mdi", OUT / "mdi")
    shutil.copytree(wheel_dir / "fonts", OUT / "fonts")
    (OUT / "theme.css").write_text(theme_css(tag, wa_pkg))
    (OUT / "elements.css").write_text(ELEMENTS_CSS)
    (OUT / "example.html").write_text(EXAMPLE_HTML)

    mdi_names = {i["name"] for i in json.loads((wheel_dir / "mdi" / "iconList.json").read_text())}
    bad = sorted(v for v in ICONS.values() if v.removeprefix("mdi:") not in mdi_names)
    texts, found, tags, missing = pages(wa_pkg, mdi_names, tag, wa_version)
    if missing or bad:
        print(
            f"icons without an MDI icon: {sorted(set(missing))}; not in MDI: {bad}", file=sys.stderr
        )
        return 1
    for name, text in texts.items():
        (PAGES / f"{name}.md").write_text(text)
    build_docs_js(docs_ts(found, tags), wa_version, mdi_version)
    print(f"wrote {', '.join(f'docs/frontend/{n}.md' for n in texts)} and docs/assets/wa/")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] != ["generate"]:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(generate())
