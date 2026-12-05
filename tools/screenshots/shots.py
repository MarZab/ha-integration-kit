"""The documentation's screenshots, taken in the Pantry component's dev Home Assistant.

Usage: shots.py <out dir> [name ...]   (tools/screenshots/take.py runs it in Pantry,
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


# In the page: the dashboard /pantry-cards, a sections view with each kind of Pantry card.
DASHBOARD = """
async () => {
  const hass = document.querySelector("home-assistant").hass;
  const dashboards = await hass.callWS({ type: "lovelace/dashboards/list" });
  if (!dashboards.some((d) => d.url_path === "pantry-cards")) {
    await hass.callWS({
      type: "lovelace/dashboards/create", url_path: "pantry-cards", title: "Kitchen",
      mode: "storage", show_in_sidebar: true, require_admin: false, icon: "mdi:silverware",
    });
  }
  const cards = [
    { type: "custom:pantry-stock-card" },
    { type: "custom:pantry-chart-card" },
    { type: "custom:pantry-shelf-card", shelf: "jams" },
    { type: "custom:pantry-low-card" },
  ];
  const views = [{ title: "Kitchen", type: "sections", sections: [{ type: "grid", cards }] }];
  await hass.callWS({ type: "lovelace/config/save", url_path: "pantry-cards", config: { views } });
}
"""


def dashboard(page: Page) -> None:
    """The dashboard with Pantry's cards, saved and opened."""
    page.evaluate(DASHBOARD)
    page.goto(page.evaluate("location.origin") + "/pantry-cards/0")
    page.wait_for_timeout(2500)


def section(page: Page) -> Locator:
    return page.locator("hui-grid-section").first


def card_picker(page: Page) -> None:
    """The dashboard in edit mode, its card picker searched for Pantry."""
    dashboard(page)
    page.goto(page.url + "?edit=1")
    page.wait_for_timeout(2000)
    page.locator('button.add[aria-label="Add card"]').first.click()
    page.wait_for_timeout(2000)
    page.get_by_text("By card", exact=True).first.click()
    page.wait_for_timeout(1500)
    page.locator("hui-card-picker input").first.click()
    page.keyboard.type("pantry")
    page.wait_for_timeout(3000)


def card_editor(page: Page) -> None:
    """The dashboard in edit mode, the jams card's editor open."""
    dashboard(page)
    page.goto(page.url + "?edit=1")
    page.wait_for_timeout(2000)
    page.locator("hui-card-edit-mode").first.click()
    page.wait_for_timeout(2500)


# In the page: Pantry's sensors exposed to Assist, as a user does in Settings > Voice assistants.
EXPOSE = """
async () => {
  const hass = document.querySelector("home-assistant").hass;
  const ids = Object.keys(hass.states).filter((id) => id.startsWith("sensor.pantry_"));
  await hass.callWS({
    type: "homeassistant/expose_entity", assistants: ["conversation"], entity_ids: ids,
    should_expose: true,
  });
}
"""


def expose(page: Page) -> None:
    """Settings > Voice assistants > Expose, with Pantry's sensors exposed."""
    page.evaluate(EXPOSE)
    page.reload()
    page.wait_for_timeout(2500)


SHOTS = [
    Shot("panel", "/pantry"),
    Shot("panel-dark", "/pantry", dark=True),
    Shot("panel-user", "/pantry", user="user"),
    Shot("panel-phone", "/pantry", user="user", size=(390, 760)),
    Shot("controls", "/pantry", size=(1200, 400), part=card("Add a jar")),
    Shot("grants", "/pantry", size=(1200, 900), part=card("Access")),
    Shot("action", "/developer-tools/action", size=(1200, 1000), then=perform_count),
    Shot("integration", "/config/integrations/integration/pantry", size=(1200, 600)),
    Shot("card", "/pantry", then=dashboard, part=section),
    Shot("card-dark", "/pantry", dark=True, then=dashboard, part=section),
    Shot("card-picker", "/pantry", size=(1200, 900), then=card_picker),
    Shot("card-editor", "/pantry", size=(1200, 900), then=card_editor),
    Shot("assist-expose", "/config/voice-assistants/expose", size=(1200, 600), then=expose),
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
