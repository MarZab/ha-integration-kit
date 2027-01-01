"""Home Assistant's own elements for panels: the template's frontend/src/kit/ha/.

Usage: ha_elements.py [--check]

A panel that uses one of Home Assistant's elements (<ha-button>, <ha-dialog>, ...) gets that
element as Home Assistant makes it: the same properties, attributes, events, slots, methods,
behaviour and look. So this copies Home Assistant's own source for them, at copier.yml's
frontend_version, into the kit: each element's whole file (src/components/ha-button.ts:
class, properties, methods, render and styles) becomes frontend/src/kit/ha/button.ts, and
the Home Assistant files they import come along into frontend/src/kit/ha/internal/.

What changes on the way, and only that:
- decorators (Home Assistant compiles with experimentalDecorators, the template does not)
  become the calls TypeScript makes for them, right after the class (internal/decorate.ts);
  @customElement registers the element under `${__KIT_WA_PREFIX__}ha-<name>`;
- import paths: the kit's layout, `.js` endings;
- element names in strings (`"ha-svg-icon"`, `localName === "ha-icon-button"`, the selectors
  given to @query) become the integration's own names where the kit carries that element; in
  templates and css the kit's Web Awesome build renames them (pantry-ha-button), as it does
  Web Awesome's. Other ha-* elements stay Home Assistant's own (LEFT_TO_HOME_ASSISTANT);
- mistakes of Home Assistant's that a panel would run into are corrected (FIXES).

Every import must be resolved through the tables below: an element the kit carries
(ELEMENTS), a Home Assistant file copied as it is (VENDORED), a kit file with the same
behaviour in place of a Home Assistant one (SHIMS), or an npm package the template's
package.json has (NPM). Anything else fails, naming the import.

Run it after changing frontend_version; --check fails when the files are not what Home
Assistant's source gives. Both fail when a copy does not declare exactly the reactive
properties (@property, @state, with their options) Home Assistant's file declares.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import sys
import urllib.request

import yaml

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "template" / "{% if frontend %}frontend{% endif %}"
OUT = FRONTEND / "src" / "kit" / "ha"
PACKAGE_JSON = ROOT / "template" / "{% if frontend %}package.json{% endif %}.jinja"
CACHE = ROOT / ".cache" / "ha-elements"
RAW = "https://raw.githubusercontent.com/home-assistant/frontend/{tag}/{path}"
WA = "@home-assistant/webawesome/dist/"

# The elements the kit carries, by Home Assistant's file: frontend/src/kit/ha/<name>.ts for
# ha-<name>. The first group is what panels use; the rest are what those are built from
# (registered too, under the integration's names, so the build renames them).
ELEMENTS = [
    "src/components/ha-adaptive-dialog.ts",
    "src/components/ha-bottom-sheet.ts",
    "src/components/ha-button.ts",
    "src/components/ha-checkbox.ts",
    "src/components/ha-dialog.ts",
    "src/components/ha-dialog-footer.ts",
    "src/components/ha-dropdown.ts",
    "src/components/ha-dropdown-item.ts",
    "src/components/ha-icon-button.ts",
    "src/components/input/ha-input.ts",
    "src/components/ha-select.ts",
    "src/components/ha-slider.ts",
    "src/components/ha-split-panel.ts",
    "src/components/ha-switch.ts",
    "src/components/ha-tab-group.ts",
    "src/components/ha-tab-group-tab.ts",
    "src/components/ha-tooltip.ts",
    # what those are made of
    "src/components/ha-combo-box-item.ts",
    "src/components/ha-dialog-header.ts",
    "src/components/ha-input-helper-text.ts",
    "src/components/ha-picker-field.ts",
    "src/components/ha-resize-handle.ts",
    "src/components/ha-ripple.ts",
    "src/components/item/ha-row-item.ts",
    "src/components/ha-svg-icon.ts",
]

# Home Assistant files copied as they are (with the same changes as the elements) into
# frontend/src/kit/ha/internal/.
VENDORED = [
    "src/common/controllers/drag-scroll-controller.ts",
    "src/common/decorators/consume.ts",
    "src/common/dom/deep-active-element.ts",
    "src/common/dom/find-autofocus-element.ts",
    "src/common/dom/fire_event.ts",
    "src/common/dom/get_main_window.ts",
    "src/common/dom/is-swipe-locked.ts",
    "src/common/dom/media_query.ts",
    "src/common/dom/open-modals.ts",
    "src/common/dom/stop_propagation.ts",
    "src/common/feature-detect/support-native-element-internals.ts",
    "src/common/util/swipe-gesture-recognizer.ts",
    "src/common/util/view-transition.ts",
    "src/components/input/wa-input-mixin.ts",
    "src/data/haptics.ts",
    "src/data/main_window.ts",
    "src/mixins/picker-mixin.ts",
    "src/mixins/scrollable-fade-mixin.ts",
    "src/resources/styles.ts",
    "src/util/is_ios.ts",
    "src/util/is_safari.ts",
]

# npm packages Home Assistant's files import, at Home Assistant's versions; the template's
# package.json must have them (types: only needed by the type checker).
NPM = {
    "lit": "3.3.3",
    "@home-assistant/webawesome": "3.15.0-ha.1",
    "@mdi/js": "7.4.47",
    "@lit/context": "1.1.6",
    "@lit-labs/observers": "2.1.0",
    "memoize-one": "6.0.0",
    "sortablejs": "1.15.7",
}
NPM_TYPES = {"sortablejs": ("@types/sortablejs", "1.15.9")}
# Imports of a package that the template has under another name (same module, same types).
NPM_ALIASES = {"@lit/reactive-element/reactive-controller": "lit"}

# Elements Home Assistant's files import that the kit does not carry: the import is left
# out and the element keeps Home Assistant's name, so on Home Assistant's page it is Home
# Assistant's own (which its page has loaded). Only where the element they come with never
# renders it by itself.
LEFT_TO_HOME_ASSISTANT = {
    "src/components/ha-icon.ts": (
        "ha-picker-field shows <ha-icon> only for its icon property (an mdi:name, loaded from "
        "Home Assistant's icon database); ha-select never sets it"
    ),
}

# Files the template's type checker rejects though Home Assistant's accepts them (its tsconfig
# differs): not type-checked here (`// @ts-nocheck`); their types still serve the panel's code.
UNCHECKED = {
    "src/common/dom/media_query.ts": "a parameter without a type",
    "src/common/dom/stop_propagation.ts": "a parameter without a type",
    "src/components/ha-select.ts": "options as strings or objects, read without narrowing",
}

# Kit files in place of Home Assistant's: (file in internal/, why, its source). The same
# behaviour for what the carried files use, without what they don't.
SHIMS: dict[str, tuple[str, str, str]] = {
    "src/types.ts": (
        "types.ts",
        "the types the copied files use from Home Assistant's src/types.ts",
        """\
export type Constructor<T = any> = new (...args: any[]) => T;

/** The part of Home Assistant's HomeAssistant type the copied files use. */
export interface HomeAssistant {
  auth: {
    external?: {
      fireMessage(message: { type: string; payload?: unknown }): void;
      [key: string]: unknown;
    };
  };
  [key: string]: unknown;
}

declare global {
  // Declared by Home Assistant elsewhere (ha-sortable): fired by ha-tab-group
  interface HASSDomEvents {
    "item-moved": { oldIndex: number; newIndex: number };
  }
}
""",
    ),
    "src/data/context/index.ts": (
        "context.ts",
        "the contexts the copied files consume, under Home Assistant's keys: on Home "
        "Assistant's page its own providers answer them",
        """\
import { createContext } from "@lit/context";

import type { HomeAssistant } from "./types.js";

/** The part of Home Assistant's HomeAssistantInternationalization the copied files use. */
export interface HomeAssistantInternationalization {
  localize: (key: string, ...args: any[]) => string;
  language: string;
  [key: string]: unknown;
}

/** The part of Home Assistant's HomeAssistantConfig the copied files use. */
export interface HomeAssistantConfig {
  auth: HomeAssistant["auth"];
  [key: string]: unknown;
}

export const internationalizationContext =
  createContext<HomeAssistantInternationalization>("hassInternationalization");

export const configContext = createContext<HomeAssistantConfig>("hassConfig");
""",
    ),
    "src/common/translations/localize.ts": (
        "localize.ts",
        "the type of Home Assistant's translation function, without its list of keys",
        """\
export type LocalizeFunc = (key: string, ...args: any[]) => string;
""",
    ),
    "src/resources/sortable.ts": (
        "sortable.ts",
        "Home Assistant's file with the type declaration of SortableJS's modular build it "
        "has elsewhere",
        """\
import type Sortable from "sortablejs";
// @ts-ignore: @types/sortablejs has no types for the modular build
import SortableCore, { AutoScroll, OnSpill } from "sortablejs/modular/sortable.core.esm.js";

SortableCore.mount(OnSpill);
SortableCore.mount(new AutoScroll());

export default SortableCore as typeof Sortable;

export type { Sortable as SortableInstance };
""",
    ),
}

DECORATE = """\
/**
 * Applies decorators the way TypeScript does with experimentalDecorators (its __decorate), so
 * Home Assistant's decorated classes behave as they do there: last decorator first, and for a
 * method or accessor its descriptor goes in and what the decorators return is defined.
 */
export function decorate(
  decorators: ((...args: any[]) => any)[],
  target: object,
  key: string,
  method = false,
): void {
  let result: PropertyDescriptor | undefined = method
    ? Object.getOwnPropertyDescriptor(target, key)
    : undefined;
  for (let i = decorators.length - 1; i >= 0; i--) {
    result = decorators[i](target, key, result) || result;
  }
  if (result) Object.defineProperty(target, key, result);
}
"""


def fetch(url: str, name: str) -> str:
    path = CACHE / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "ha-integration-kit"})
        with urllib.request.urlopen(req) as r:
            path.write_bytes(r.read())
    return path.read_text()


def frontend_version() -> str:
    return str(yaml.safe_load((ROOT / "copier.yml").read_text())["frontend_version"]["default"])


class ElementError(Exception):
    """Home Assistant's source can't be carried as it is: what and where."""


# ---------------------------------------------------------------------------------------------
# Reading TypeScript: where the code is (not strings, templates' text or comments)


@dataclass
class Source:
    text: str
    code: str = ""  # text with strings', templates' and comments' contents blanked
    strings: list[tuple[int, int]] = field(default_factory=list)  # "..." and '...' spans

    def __post_init__(self) -> None:
        self.code, self.strings = scan(self.text)


REGEX_AFTER = set("(,=:[!&|?{};+-*%<>~^") | {""}
REGEX_KEYWORDS = ("return", "typeof", "case", "in", "of", "delete", "void", "throw", "new")


def scan(text: str) -> tuple[str, list[tuple[int, int]]]:
    """The text with what isn't code blanked (newlines kept), and its string literals."""
    out = list(text)
    strings: list[tuple[int, int]] = []
    stack: list[str] = []  # "{" or "${" (inside a template's substitution)
    i, n = 0, len(text)

    def blank(a: int, b: int) -> None:
        for k in range(a, b):
            if out[k] != "\n":
                out[k] = " "

    def template(i: int) -> int:
        """From after a backtick: to after the closing one, or into a ${."""
        start = i
        while i < n:
            c = text[i]
            if c == "\\":
                i += 2
                continue
            if c == "`":
                blank(start, i)
                return i + 1
            if text.startswith("${", i):
                blank(start, i)
                stack.append("${")
                return i + 2
            i += 1
        raise ElementError("unterminated template literal")

    while i < n:
        c = text[i]
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j == -1 else j
            blank(i, j)
            i = j
        elif text.startswith("/*", i):
            j = text.index("*/", i + 2) + 2
            blank(i, j)
            i = j
        elif c in "\"'":
            j = i + 1
            while text[j] != c:
                j += 2 if text[j] == "\\" else 1
            strings.append((i, j + 1))
            blank(i + 1, j)
            i = j + 1
        elif c == "`":
            i = template(i + 1)
        elif c == "{":
            stack.append("{")
            i += 1
        elif c == "}":
            if stack and stack.pop() == "${":
                i = template(i + 1)
            else:
                i += 1
        elif c == "/" and regex_allowed("".join(out[:i])):
            j = i + 1
            in_class = False
            while text[j] != "/" or in_class:
                if text[j] == "\\":
                    j += 1
                elif text[j] == "[":
                    in_class = True
                elif text[j] == "]":
                    in_class = False
                j += 1
            blank(i + 1, j)
            i = j + 1
        else:
            i += 1
    return "".join(out), strings


def regex_allowed(before: str) -> bool:
    stripped = before.rstrip()
    if stripped.endswith(REGEX_KEYWORDS):
        return re.search(rf"\b(?:{'|'.join(REGEX_KEYWORDS)})$", stripped) is not None
    return stripped[-1:] in REGEX_AFTER


def matching(code: str, i: int) -> int:
    """The index after the bracket that closes the one at i (in blanked code)."""
    pairs = {"(": ")", "{": "}", "[": "]"}
    depth = 0
    opening = code[i]
    for j in range(i, len(code)):
        if code[j] == opening:
            depth += 1
        elif code[j] == pairs[opening]:
            depth -= 1
            if depth == 0:
                return j + 1
    raise ElementError(f"no closing {pairs[opening]}")


# ---------------------------------------------------------------------------------------------
# Making a Home Assistant file the kit's


@dataclass
class Decorated:
    name: str
    decorators: list[str]
    static: bool
    method: bool


MODIFIERS = r"(?:(?:public|private|protected|static|readonly|override|declare|abstract)\s+)*"


def kit_path(ha_path: str) -> str:
    """Where a Home Assistant file is in frontend/src/kit/ha/."""
    if ha_path in ELEMENTS:
        return f"{PurePosixPath(ha_path).stem.removeprefix('ha-')}.ts"
    if ha_path in SHIMS:
        return f"internal/{SHIMS[ha_path][0]}"
    if ha_path in VENDORED:
        return f"internal/{PurePosixPath(ha_path).stem}.ts"
    raise KeyError(ha_path)


def tags() -> set[str]:
    """The element names the kit carries: ha-button, ..."""
    return {PurePosixPath(p).stem for p in ELEMENTS}


def prefixed(tag: str) -> str:
    return f"`${{__KIT_WA_PREFIX__}}{tag}`"


class Converter:
    """One Home Assistant file, made the kit's."""

    def __init__(self, ha_path: str, text: str, tree: set[str], npm: set[str]):
        self.ha_path = ha_path
        self.src = Source(text)
        self.tree = tree
        self.npm = npm
        self.edits: list[tuple[int, int, str]] = []
        self.imports: list[str] = []  # Home Assistant files this one needs
        self.registered: list[str] = []  # elements it registers
        self.uses_prefix = False
        self.uses_decorate = False

    def fail(self, what: str) -> ElementError:
        return ElementError(f"{self.ha_path}: {what}")

    def convert(self) -> str:
        self.rewrite_imports()
        self.rewrite_classes()
        self.rewrite_tag_strings()
        text = self.src.text
        for start, end, new in sorted(self.edits, reverse=True):
            text = text[:start] + new + text[end:]
        head = []
        if self.uses_decorate:
            head.append(f'import {{ decorate }} from "{self.relative("internal/decorate.ts")}";\n')
        if self.uses_prefix:
            head.append("\ndeclare const __KIT_WA_PREFIX__: string;\n")
        if head:
            text = insert_after_imports(text, "".join(head))
        return text

    # imports ---------------------------------------------------------------------------------

    def relative(self, target: str) -> str:
        here = posixpath.dirname(kit_path(self.ha_path))
        rel = posixpath.relpath(target, here or ".")
        rel = rel if rel.startswith(".") else f"./{rel}"
        return rel.removesuffix(".ts") + ".js"

    def rewrite_imports(self) -> None:
        code = self.src.code
        for start, end in self.src.strings:
            if not re.search(r"(?:\bfrom|\bimport\s*\(?)\s*$", code[max(0, start - 40) : start]):
                continue
            spec = self.src.text[start + 1 : end - 1]
            starts = list(re.finditer(r"(?m)^(?:import|export)\b", code[:start]))
            statement = starts[-1] if starts else None
            if statement is None:
                raise self.fail(f'an import of "{spec}" the kit can\'t read')
            type_only = code[statement.start() : start].startswith(("import type", "export type"))
            new = self.resolve(spec, type_only)
            if new is None:  # left to Home Assistant: the import goes
                stop = end + 1 if self.src.text[end : end + 1] == ";" else end
                stop += self.src.text[stop : stop + 1] == "\n"
                self.edits.append((statement.start(), stop, ""))
            elif new != spec:
                self.edits.append((start, end, json.dumps(new)))
            if spec == "lit/decorators":  # @customElement is applied by the kit's own call
                names = code[statement.start() : start]
                for m in re.finditer(r"\bcustomElement\b\s*,?\s*", names):
                    a = statement.start() + m.start()
                    self.edits.append((a, statement.start() + m.end(), ""))

    def resolve(self, spec: str, type_only: bool) -> str | None:
        if spec.startswith("."):
            target = posixpath.normpath(posixpath.join(posixpath.dirname(self.ha_path), spec))
            for candidate in (f"{target}.ts", f"{target}/index.ts"):
                if candidate in LEFT_TO_HOME_ASSISTANT:
                    return None
                if candidate in ELEMENTS or candidate in VENDORED or candidate in SHIMS:
                    if candidate not in SHIMS:
                        self.imports.append(candidate)
                    return self.relative(kit_path(candidate))
            raise self.fail(f'imports "{spec}" ({target}), which the kit does not carry')
        spec = NPM_ALIASES.get(spec, spec)
        package = "/".join(spec.split("/")[: 2 if spec.startswith("@") else 1])
        if package not in self.npm:
            raise self.fail(f'imports "{spec}": add {package} to the template\'s package.json')
        if spec.startswith(WA) and not spec.endswith(".js"):
            return f"{spec}.js"
        if spec == "lit/decorators":
            return "lit/decorators.js"
        if spec.startswith("lit/directives/") and not spec.endswith(".js"):
            return f"{spec}.js"
        if spec.startswith("@lit-labs/observers/") and not spec.endswith(".js"):
            return f"{spec}.js"
        return spec

    # classes and decorators -----------------------------------------------------------------

    def rewrite_classes(self) -> None:
        code = self.src.code
        handled: set[int] = set()
        for m in re.finditer(r"\bclass\s+(\w+)[^{;]*?\{", code):
            body_start = m.end() - 1
            body_end = matching(code, body_start)
            members = self.class_decorators(m.group(1), body_start, body_end, handled)
            element = self.element_decorator(m.start(), handled)
            lines = []
            indent = re.match(r"[ \t]*", code[code.rfind("\n", 0, m.start()) + 1 :]).group(0)
            for d in members:
                target = m.group(1) if d.static else f"{m.group(1)}.prototype"
                args = f"[{', '.join(d.decorators)}], {target}, {json.dumps(d.name)}"
                lines.append(f"decorate({args}{', true' if d.method else ''});")
            if element:
                self.registered.append(element)
                self.uses_prefix = True
                tag = prefixed(element)
                lines.append(f"if (!customElements.get({tag})) customElements.define({tag}, ")
                lines[-1] += f"{m.group(1)});"
            if lines:
                self.uses_decorate |= bool(members)
                text = "".join(f"\n{indent}{line}" for line in lines)
                self.edits.append((body_end, body_end, text))
        for d in re.finditer(r"(?<![\w$.])@\w", code):
            if d.start() not in handled:
                line = code.count("\n", 0, d.start()) + 1
                raise self.fail(f"a decorator the kit can't apply, line {line}")

    def decorator_at(self, i: int) -> int:
        """The end of the decorator starting at i (@name or @name(...))."""
        code = self.src.code
        m = re.compile(r"@[\w.]+").match(code, i)
        if not m:
            raise self.fail("unreadable decorator")
        j = m.end()
        k = j
        while k < len(code) and code[k] in " \t":
            k += 1
        return matching(code, k) if code[k : k + 1] == "(" else j

    def class_decorators(
        self, cls: str, start: int, end: int, handled: set[int]
    ) -> list[Decorated]:
        code = self.src.code
        out: list[Decorated] = []
        i = start + 1
        pending: list[tuple[int, int]] = []
        while i < end - 1:
            c = code[i]
            if c in "({[":
                i = matching(code, i)
                continue
            if c == "@" and re.match(r"@\w", code[i : i + 2]):
                j = self.decorator_at(i)
                pending.append((i, j))
                handled.add(i)
                i = j
                continue
            if pending and not c.isspace():
                member = re.compile(
                    rf"{MODIFIERS}(?:(get|set)\s+)?([\w$]+)\s*([?!]?)\s*(\(|<)?"
                ).match(code, i)
                if not member:
                    raise self.fail(f"a decorated member of {cls} the kit can't read")
                static = "static" in code[i : member.start(2)].split()
                method = bool(member.group(1) or member.group(4))
                texts = [self.decorator_text(a, b) for a, b in pending]
                out.append(Decorated(member.group(2), texts, static, method))
                for a, b in pending:
                    self.remove(a, b)
                pending = []
            i += 1
        if pending:
            raise self.fail(f"a decorator at the end of {cls}")
        return out

    def remove(self, a: int, b: int) -> None:
        """Takes out a decorator: its whole line when it has one of its own."""
        text = self.src.text
        line_start = text.rfind("\n", 0, a) + 1
        line_end = text.find("\n", b)
        if not text[line_start:a].strip() and not text[b:line_end].strip():
            self.edits.append((line_start, line_end + 1, ""))
        else:
            stop = b
            while text[stop : stop + 1] in (" ", "\t"):
                stop += 1
            self.edits.append((a, stop, ""))

    def decorator_text(self, a: int, b: int) -> str:
        """A decorator's expression; the selectors of @query/@queryAll use the integration's
        element names."""
        text = self.src.text[a + 1 : b]
        if re.match(r"query(?:All|AssignedElements)?\b", text):
            text = re.sub(
                r"\"([^\"]*)\"",
                lambda m: self.selector(m.group(1)),
                text,
            )
        return text

    def selector(self, selector: str) -> str:
        names = "|".join(sorted(tags(), key=len, reverse=True))
        pattern = rf"(?<![-.\w#])(wa-[a-z][a-z-]*|{names})(?![-\w])"
        if not re.search(pattern, selector):
            return json.dumps(selector)
        self.uses_prefix = True
        body = re.sub(pattern, r"${__KIT_WA_PREFIX__}\1", selector.replace("`", "\\`"))
        return f"`{body}`"

    def element_decorator(self, class_start: int, handled: set[int]) -> str | None:
        """@customElement("ha-x") before the class: its name; the decorator is taken out."""
        code = self.src.code
        before = code[:class_start]
        found = list(re.finditer(r"@customElement\(\s*\"\s*\"\s*\)", before))
        m = found[-1] if found else None
        if not m or before[m.end() :].replace("export", "").strip():
            return None
        handled.add(m.start())
        tag = json.loads(self.src.text[m.start() + len("@customElement(") : m.end() - 1].strip())
        self.remove(m.start(), m.end())
        return tag

    # element names in strings ---------------------------------------------------------------

    def rewrite_tag_strings(self) -> None:
        code = self.src.code
        declared = [
            (m.end() - 1, matching(code, m.end() - 1))
            for m in re.finditer(r"\bdeclare\s+global\s*\{", code)
        ]
        names = tags()
        for start, end in self.src.strings:
            value = self.src.text[start + 1 : end - 1]
            if value not in names or any(a < start < b for a, b in declared):
                continue
            if any(a <= start < b for a, b, _ in self.edits):
                continue
            self.uses_prefix = True
            self.edits.append((start, end, prefixed(value)))


# ---------------------------------------------------------------------------------------------
# The reactive properties, read from Home Assistant's file and from the copy (on their own, not
# through the Converter: a property it drops shows up as a difference)


def _options(text: str) -> str:
    return re.sub(r"\s+", "", text).replace(",}", "}")


def ha_properties(text: str) -> list[tuple[str, str, str]]:
    """@property(...) / @state(...) in a Home Assistant file: (member, decorator, options)."""
    code = Source(text).code
    found = []
    for m in re.finditer(r"(?<![\w$.])@(property|state)\s*\(", code):
        end = matching(code, m.end() - 1)
        rest = code[end:]
        # other decorators of the same member, then its modifiers and name
        member = re.match(
            rf"(?:\s*@[\w.]+(?:\s*\((?:[^()]|\([^()]*\))*\))?)*\s*{MODIFIERS}"
            r"(?:(?:get|set|accessor)\s+)?([\w$]+)",
            rest,
        )
        if not member:
            raise ElementError(f"a @{m.group(1)} without a member at {code[m.start() : end]}")
        found.append((member.group(1), m.group(1), _options(text[m.end() : end - 1])))
    return sorted(found)


def kit_properties(text: str) -> list[tuple[str, str, str]]:
    """property(...) / state(...) in the copy's decorate([...], X.prototype, "member") calls."""
    code = Source(text).code
    found = []
    for m in re.finditer(r"\bdecorate\(\[", code):
        end = matching(code, m.end() - 1)
        member = re.match(r"\s*,\s*[\w$]+(?:\.prototype)?\s*,\s*\"([\w$]+)\"", text[end:])
        if not member:
            raise ElementError(f"unreadable decorate call: {text[m.start() : end]}")
        for d in re.finditer(r"(?<![\w$.])(property|state)\(", code[m.end() : end]):
            start = m.end() + d.end() - 1
            close = matching(code, start)
            found.append((member.group(1), d.group(1), _options(text[start + 1 : close - 1])))
    return sorted(found)


def check_properties(ha_path: str, ha_text: str, kit_text: str) -> None:
    ha, kit = ha_properties(ha_text), kit_properties(kit_text)
    if ha != kit:
        missing = [f"{n} (@{d}({o}))" for n, d, o in ha if (n, d, o) not in kit]
        extra = [f"{n} ({d}({o}))" for n, d, o in kit if (n, d, o) not in ha]
        raise ElementError(
            f"the copy of {ha_path} does not declare Home Assistant's reactive properties: "
            f"missing {', '.join(missing) or 'none'}; not in Home Assistant's "
            f"{', '.join(extra) or 'none'}"
        )


def insert_after_imports(text: str, addition: str) -> str:
    """Adds lines after the file's last top-level import."""
    code = Source(text).code
    last = 0
    for m in re.finditer(r"(?m)^import\b", code):
        semi = code.find(";", m.start())
        last = semi + 1
    if not last:
        return addition.lstrip("\n") + "\n" + text
    line_end = text.find("\n", last)
    return text[: line_end + 1] + addition + text[line_end + 1 :]


# ---------------------------------------------------------------------------------------------
# The kit's files


# Fixes to Home Assistant's own code: what is right now, the text, its replacement. When the text is
# gone this fails: check whether the fix is still needed.
FIXES: dict[str, list[tuple[str, str, str]]] = {
    "src/components/ha-split-panel.ts": [
        (
            "the halves are side by side without --ha-split-panel-min: a 0 in clamp() needs a unit",
            "--min: var(--ha-split-panel-min, 0);",
            "--min: var(--ha-split-panel-min, 0px);",
        ),
    ],
    "src/components/ha-resize-handle.ts": [
        (
            "a button in the handle is a button also under the integration's element names",
            '[role="button"], ha-icon-button, ha-button\';\n',
            '[role="button"]\' +\n'
            "  // the kit's: the names its buttons have here\n"
            "  `, ${__KIT_WA_PREFIX__}ha-icon-button, ${__KIT_WA_PREFIX__}ha-button`;\n",
        ),
    ],
    "src/components/ha-bottom-sheet.ts": [
        (
            "a sheet closed by a swipe opens in its place the next time",
            '      fireEvent(this, "closed");\n',
            "      // the kit's: the swipe that closed it\n"
            '      this.style.removeProperty("--dialog-transform");\n'
            '      fireEvent(this, "closed");\n',
        ),
        (
            "prevent-scrim-close also stops an Escape while the focus is outside the sheet",
            "    if (this.preventScrimClose && this._escapePressed && sourceIsDrawer) {\n",
            "    // the kit's: _drawerOpen, still true unless the sheet itself closes\n"
            "    const asked = this._escapePressed || this._drawerOpen;\n"
            "    if (this.preventScrimClose && asked && sourceIsDrawer) {\n",
        ),
    ],
}


def fixed(ha_path: str, text: str) -> str:
    for what, wrong, right in FIXES.get(ha_path, []):
        if text.count(wrong) != 1:
            raise ElementError(f"{ha_path}: a fix no longer fits, is it still needed? ({what})")
        text = text.replace(wrong, right)
    return text


def extended(text: str) -> str | None:
    """The Web Awesome element a Home Assistant element extends (button), if it does."""
    imports = {
        m.group(1): m.group(2)
        for m in re.finditer(rf'import (\w+) from "{WA}components/([\w-]+)/\2(?:\.js)?";', text)
    }
    base = re.search(r"^export class \w+ extends (\w+)\s*\{", text, re.M)
    return imports.get(base.group(1)) if base else None


def header(ha_path: str, tag: str, text: str) -> str:
    """The note at the top of a copied file."""
    name = PurePosixPath(ha_path).stem
    if ha_path in ELEMENTS:
        what = f"Home Assistant's <{name}> for panels"
    else:
        what = f"Home Assistant's {ha_path.removeprefix('src/')}, which the kit's elements use"
    lines = [
        f"{what} (from ha-integration-kit; do not edit, `mise run kit:update` replaces "
        "frontend/src/kit/).",
        f"Copied by the kit's tools/ha_elements.py from Home Assistant frontend {tag}, {ha_path} "
        "(Apache-2.0, https://github.com/home-assistant/frontend): its own code, with "
        "decorators applied as calls, the kit's import paths and the integration's element "
        "names.",
    ]
    if ha_path in FIXES:
        lines.append(f"Corrected: {'; '.join(what for what, _, _ in FIXES[ha_path])}.")
    if base := extended(text):
        lines.append(f"It extends Web Awesome's <wa-{base}>.")
    return "".join(f"// {line}\n" for line in wrap(lines)) + "\n"


def wrap(paragraphs: list[str], width: int = 97) -> list[str]:
    out = []
    for p in paragraphs:
        line = ""
        for word in p.split():
            if line and len(line) + 1 + len(word) > width:
                out.append(line)
                line = word
            else:
                line = f"{line} {word}" if line else word
        out.append(line)
    return out


def template_packages() -> set[str]:
    text = PACKAGE_JSON.read_text()
    text = re.sub(r"\{\{[^}]*\}\}", "x", text)
    package = json.loads(text)
    return set(package.get("dependencies", {})) | set(package.get("devDependencies", {}))


def check_packages(have: set[str]) -> None:
    missing = [f'"{p}": "{v}"' for p, v in NPM.items() if p not in have]
    missing += [f'"{t}": "{v}" (devDependencies)' for t, v in NPM_TYPES.values() if t not in have]
    if missing:
        raise ElementError(
            f"the template's package.json lacks what Home Assistant's elements import: "
            f"{', '.join(missing)}"
        )


def files() -> dict[str, str]:
    """frontend/src/kit/ha/'s files: path -> text."""
    tag = frontend_version()
    have = template_packages()
    check_packages(have)
    tree_json = json.loads(
        fetch(
            f"https://api.github.com/repos/home-assistant/frontend/git/trees/{tag}?recursive=1",
            f"{tag}/tree.json",
        )
    )
    tree = {e["path"] for e in tree_json["tree"]}
    out: dict[str, str] = {}
    todo = list(ELEMENTS)
    done: set[str] = set()
    while todo:
        path = todo.pop(0)
        if path in done:
            continue
        done.add(path)
        if path not in tree:
            raise ElementError(f"{path} is not in Home Assistant frontend {tag}")
        text = fetch(RAW.format(tag=tag, path=path), f"{tag}/{path}")
        conv = Converter(path, text, tree, have)
        converted = fixed(path, conv.convert())
        check_properties(path, text, converted)
        if path in UNCHECKED:
            converted = f"// @ts-nocheck: {UNCHECKED[path]}\n" + converted
        out[kit_path(path)] = header(path, tag, text) + converted
        todo += [p for p in conv.imports if p not in done]
    unused = [p for p in [*VENDORED, *UNCHECKED] if p not in done]
    if unused:
        raise ElementError(f"vendored but not imported by any element: {', '.join(unused)}")
    for ha_path, (name, why, source) in SHIMS.items():
        note = (
            f"In place of Home Assistant's {ha_path.removeprefix('src/')} (frontend {tag}) for "
            f"the kit's copies of its elements: {why}. From ha-integration-kit; do not edit, "
            "`mise run kit:update` replaces frontend/src/kit/."
        )
        out[f"internal/{name}"] = "".join(f"// {line}\n" for line in wrap([note])) + source
    out["internal/decorate.ts"] = (
        "// From ha-integration-kit (do not edit, `mise run kit:update` replaces "
        "frontend/src/kit/).\n" + DECORATE
    )
    return dict(sorted(out.items()))


def main(argv: list[str]) -> int:
    try:
        want = files()
    except ElementError as e:
        print(f"ha_elements.py: {e}", file=sys.stderr)
        return 1
    if "--check" in argv:
        have = (
            {p.relative_to(OUT).as_posix(): p.read_text() for p in OUT.rglob("*.ts")}
            if OUT.exists()
            else {}
        )
        if have != want:
            print(
                f"{OUT.relative_to(ROOT)} is out of date: run tools/ha_elements.py", file=sys.stderr
            )
            return 1
        return 0
    if OUT.exists():
        shutil.rmtree(OUT)
    for name, text in want.items():
        (OUT / name).parent.mkdir(parents=True, exist_ok=True)
        (OUT / name).write_text(text)
    elements = sorted(n for n in want if "/" not in n)
    where = OUT.relative_to(ROOT) if OUT.is_relative_to(ROOT) else OUT
    print(f"wrote {where}/: {', '.join(elements)} and internal/")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
