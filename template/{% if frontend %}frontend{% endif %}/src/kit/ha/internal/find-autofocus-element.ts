// Home Assistant's common/dom/find-autofocus-element.ts, which the kit's elements use (from
// ha-integration-kit; do not edit, `mise run kit:update` replaces frontend/src/kit/).
// Copied by the kit's tools/ha_elements.py from Home Assistant frontend 20261230.0,
// src/common/dom/find-autofocus-element.ts (Apache-2.0,
// https://github.com/home-assistant/frontend): its own code, with decorators applied as calls, the
// kit's import paths and the integration's element names.

// Wrappers like ha-adaptive-dialog pass their content in through slots.
export const findAutofocusElement = (host: HTMLElement): HTMLElement | null => {
  const element = host.querySelector<HTMLElement>("[autofocus]");
  if (element) {
    return element;
  }
  for (const slot of host.querySelectorAll("slot")) {
    for (const assigned of slot.assignedElements({ flatten: true })) {
      if (assigned.matches("[autofocus]")) {
        return assigned as HTMLElement;
      }
      const nested = assigned.querySelector<HTMLElement>("[autofocus]");
      if (nested) {
        return nested;
      }
    }
  }
  return null;
};
