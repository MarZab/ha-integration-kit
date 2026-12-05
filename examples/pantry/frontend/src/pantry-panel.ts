// The Pantry panel, for the documentation's screenshots (tools/screenshots.py): the shelves the
// user may read, chosen with Select, the chosen shelf's jars, and who may use them (a grant editor
// on the kit's <domain>/access/* commands: who may do what with each shelf this user may manage).

import "@home-assistant/webawesome/dist/components/input/input.js";
import "@home-assistant/webawesome/dist/components/option/option.js";
import "@home-assistant/webawesome/dist/components/select/select.js";
import { css, html } from "lit";

import "./kit/ha/button.js";
import "./kit/ha/switch.js";
import { cardStyles, checkedOf, KitPanel, options, valueOf } from "./kit/index.js";

interface Grant {
  who: string;
  level: string;
}

const LEVELS = [
  { value: "none", label: "No access" },
  { value: "read", label: "View" },
  { value: "control", label: "Use" },
  { value: "edit", label: "Edit" },
];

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
    grants: { state: true },
  };
  declare shelves?: Shelf[];
  declare shelf?: string;
  declare admin?: boolean;
  declare jar: string;
  declare labels: boolean;
  declare grants?: Record<string, Grant[]>;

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
      .grants {
        width: 100%;
        border-spacing: 12px 8px;
        margin: 0 -12px;
      }
      .grants th {
        text-align: left;
        font-weight: 500;
      }
    `,
  ];

  protected async firstHass() {
    const result = await this.callWS<{ shelves: Shelf[]; admin: boolean }>({ type: "pantry/shelves" });
    this.shelves = result.shelves;
    this.admin = result.admin;
    this.shelf = result.shelves[0]?.id;
    await this.loadGrants();
  }

  /** Each shelf's grants, for the shelves this user may change the grants of. */
  private async loadGrants() {
    const grants: Record<string, Grant[]> = {};
    for (const shelf of this.shelves ?? []) {
      try {
        const result = await this.hass!.callWS<{ grants: Grant[] }>({
          type: "pantry/access/grants",
          resource: `shelf:${shelf.id}`,
        });
        grants[shelf.id] = result.grants;
      } catch {
        // not this user's to change
      }
    }
    this.grants = grants;
  }

  private async setLevel(shelf: string, who: string, level: string) {
    const grants = (this.grants?.[shelf] ?? []).filter((g) => g.who !== who);
    if (level !== "none") grants.push({ who, level });
    await this.callWS({ type: "pantry/access/set", resource: `shelf:${shelf}`, grants });
    await this.loadGrants();
  }

  /** Who may do what with which shelf: a row for each person, a column for each shelf. */
  private renderGrants() {
    const shelves = (this.shelves ?? []).filter((s) => this.grants?.[s.id]);
    if (!shelves.length) return "";
    const people = Object.values(this.hass!.states)
      .filter((s) => s.entity_id.startsWith("person."))
      .map((s) => ({ who: s.entity_id, name: String(s.attributes.friendly_name ?? s.entity_id) }));
    const rows = [...people, { who: "everyone", name: "Everyone" }, { who: "automations", name: "Automations" }];
    const level = (shelf: string, who: string) =>
      this.grants![shelf].find((g) => g.who === who)?.level ?? "none";
    return html`<div class="card">
      <h2>Access</h2>
      <table class="grants">
        <tr>
          <th></th>
          ${shelves.map((shelf) => html`<th>${shelf.name}</th>`)}
        </tr>
        ${rows.map(
          (row) => html`<tr>
            <td>${row.name}</td>
            ${shelves.map(
              (shelf) => html`<td>
                <wa-select
                  size="small"
                  .value=${level(shelf.id, row.who)}
                  @change=${(e: Event) => this.setLevel(shelf.id, row.who, valueOf(e))}
                >
                  ${options(LEVELS)}
                </wa-select>
              </td>`,
            )}
          </tr>`,
        )}
      </table>
    </div>`;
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
          @change=${(e: Event) => (this.shelf = valueOf(e))}
        >
          ${options(this.shelves.map((s) => ({ value: s.id, label: s.name })))}
        </wa-select>
        <wa-input
          label="New jar"
          .value=${this.jar}
          @input=${(e: Event) => (this.jar = valueOf(e))}
        ></wa-input>
        <ha-button ?disabled=${!this.jar}>Add a jar</ha-button>
        <ha-switch
          ?checked=${this.labels}
          @change=${(e: Event) => (this.labels = checkedOf(e))}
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
      ${this.renderGrants()}
    </div>`;
  }
}

if (!customElements.get("pantry-panel")) customElements.define("pantry-panel", PantryPanel);
