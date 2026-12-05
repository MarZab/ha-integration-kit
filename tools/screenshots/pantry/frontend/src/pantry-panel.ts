// The Pantry panel, for the documentation's screenshots (tools/screenshots.py): the shelves the
// user may read, chosen with Select, and the chosen shelf's jars and grants.

import "@home-assistant/webawesome/dist/components/input/input.js";
import "@home-assistant/webawesome/dist/components/option/option.js";
import "@home-assistant/webawesome/dist/components/select/select.js";
import { css, html, nothing } from "lit";

import { GrantEditor } from "./kit/grant-editor.js";
import "./kit/ha/button.js";
import "./kit/ha/switch.js";
import { cardStyles, KitPanel } from "./kit/index.js";

interface Shelf {
  id: string;
  name: string;
  jars: Record<string, number>;
}

export class PantryPanel extends KitPanel {
  static properties = {
    shelves: { state: true },
    shelf: { state: true },
    admin: { state: true },
    jar: { state: true },
    labels: { state: true },
  };
  declare shelves?: Shelf[];
  declare shelf?: string;
  declare admin?: boolean;
  declare jar: string;
  declare labels: boolean;

  constructor() {
    super();
    this.jar = "Plum jam";
    this.labels = true;
  }

  static styles = [
    KitPanel.styles,
    cardStyles,
    css`
      .content {
        max-width: 720px;
        margin: 0 auto;
        display: grid;
        gap: 16px;
      }
      .row {
        display: flex;
        gap: 12px;
        align-items: center;
        flex-wrap: wrap;
      }
      ul {
        margin: 0;
        padding-left: 20px;
      }
      .empty {
        color: var(--error-color);
      }
    `,
  ];

  protected async firstHass() {
    const result = await this.callWS<{ shelves: Shelf[]; admin: boolean }>({ type: "pantry/shelves" });
    this.shelves = result.shelves;
    this.admin = result.admin;
    this.shelf = result.shelves[0]?.id;
  }

  protected renderContent() {
    if (!this.shelves) return html`<div class="content">…</div>`;
    if (!this.shelves.length) {
      return html`<div class="content"><div class="card">Nobody gave you a shelf yet.</div></div>`;
    }
    const shelf = this.shelves.find((s) => s.id === this.shelf) ?? this.shelves[0];
    return html`<div class="content">
      <div class="card row">
        <wa-select
          label="Shelf"
          .value=${shelf.id}
          @change=${(e: Event) => (this.shelf = (e.target as HTMLSelectElement).value)}
        >
          ${this.shelves.map((s) => html`<wa-option value=${s.id}>${s.name}</wa-option>`)}
        </wa-select>
        <wa-input
          label="New jar"
          .value=${this.jar}
          @input=${(e: Event) => (this.jar = (e.target as HTMLInputElement).value)}
        ></wa-input>
        <ha-button ?disabled=${!this.jar}>Add a jar</ha-button>
        <ha-switch
          ?checked=${this.labels}
          @change=${(e: Event) => (this.labels = (e.target as HTMLInputElement).checked)}
          >Labels</ha-switch
        >
        <ha-button appearance="plain">Print labels</ha-button>
        <ha-button variant="danger" appearance="plain">Clear the shelf</ha-button>
      </div>
      <div class="card">
        <h2>${shelf.name}</h2>
        <ul>
          ${Object.entries(shelf.jars).map(
            ([name, count]) =>
              html`<li class=${count ? "" : "empty"}>${name}: ${count === 1 ? "1 jar" : count ? `${count} jars` : "empty"}</li>`,
          )}
        </ul>
      </div>
      ${this.admin
        ? html`<div class="card">
            <h2>Who may use this shelf</h2>
            ${GrantEditor({
              hass: this.hass,
              domain: "pantry",
              resource: `shelf:${shelf.id}`,
              levels: { read: "See the jars", control: "Take jars", edit: "Manage the shelf" },
            })}
          </div>`
        : nothing}
    </div>`;
  }
}

if (!customElements.get("pantry-panel")) customElements.define("pantry-panel", PantryPanel);
