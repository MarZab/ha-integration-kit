"""The documentation's screenshots, taken in the Pantry component's dev Home Assistant.

Usage: shots.py <out dir> [name ...]   (tools/screenshots.py runs it in the generated component,
with Playwright, through devenv.playwright; names: only those shots)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import json
import os
from pathlib import Path
import sys
import time

from devha import DevHA
from playwright.sync_api import Locator, Page, sync_playwright


@dataclass
class Shot:
    name: str
    path: str
    user: str = "dev"
    dark: bool = False
    size: tuple[int, int] = (1200, 760)
    then: Callable[[Page], None] | None = None
    """Before the shot: clicks, typing."""
    part: Callable[[Page], Locator] | None = None
    """Only this part of the page."""


def card(text: str) -> Callable[[Page], Locator]:
    return lambda page: page.locator("pantry-panel .card", has_text=text).first


def perform_count(page: Page) -> None:
    """Developer tools > Actions: pantry.count on the jams shelf, performed, with its response."""
    page.get_by_text("YAML mode").first.click()
    page.wait_for_timeout(500)
    editor = page.locator(".cm-content").first
    editor.click()
    page.keyboard.press("ControlOrMeta+a")
    page.keyboard.type("action: pantry.count\ndata:\n  shelf: jams\n")
    page.wait_for_timeout(500)
    page.get_by_role("button", name="Perform action").first.click()
    page.wait_for_timeout(1500)


SHOTS = [
    Shot("panel", "/pantry"),
    Shot("panel-dark", "/pantry", dark=True),
    Shot("panel-user", "/pantry", user="user"),
    Shot("panel-phone", "/pantry", user="user", size=(390, 760)),
    Shot("controls", "/pantry", size=(1200, 400), part=card("Add a jar")),
    Shot("grant-editor", "/pantry", part=card("Who may use this shelf")),
    Shot("grant-editor-dark", "/pantry", dark=True, part=card("Who may use this shelf")),
    Shot("action", "/developer-tools/action", size=(1200, 1000), then=perform_count),
    Shot("integration", "/config/integrations/integration/pantry", size=(1200, 600)),
]


def take(page: Page, base: str, shot: Shot, out: Path) -> None:
    page.goto(base + shot.path)
    page.wait_for_timeout(2500)
    if shot.then:
        shot.then(page)
    target = out / f"{shot.name}.png"
    if shot.part:
        shot.part(page).screenshot(path=str(target))
    else:
        page.screenshot(path=str(target))
    print(target)


def wait_running(ha: DevHA, timeout: float = 120) -> None:
    """Until Home Assistant has started (its "starting" toast would be in the pictures)."""
    end = time.monotonic() + timeout
    while ha.get("/api/config")["state"] != "RUNNING":
        if time.monotonic() > end:
            sys.exit("Home Assistant did not finish starting")
        time.sleep(1)
    time.sleep(8)  # the "started" toast goes away


def main(argv: list[str]) -> int:
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    only = set(argv[1:])
    admin = DevHA()
    admin.wait_up()
    admin.login()
    wait_running(admin)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        for shot in SHOTS:
            if only and shot.name not in only:
                continue
            ha = DevHA(user=shot.user)
            ha.wait_up()
            tokens = json.dumps(json.dumps(ha.browser_tokens()))
            width, height = shot.size
            page = browser.new_page(
                viewport={"width": width, "height": height},
                color_scheme="dark" if shot.dark else "light",
                device_scale_factor=2,
            )
            page.add_init_script(f"localStorage.setItem('hassTokens', {tokens})")
            take(page, ha.base, shot, out)
            page.close()
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
