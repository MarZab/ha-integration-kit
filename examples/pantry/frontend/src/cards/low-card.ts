// Pantry's running-low card: empty and nearly empty jars, with a way to the panel.

import "@home-assistant/webawesome/dist/components/badge/badge.js";
import { css, html } from "lit";

import "../kit/ha/button.js";
import { type CardConfig, type GridOptions, KitCard } from "../kit/kit-card.js";
import { loadShelves, type Shelf } from "./shelves.js";

interface Low {
  jar: string;
  shelf: string;
  count: number;
}

export class LowCard extends KitCard<CardConfig> {
  static properties = { low: { state: true } };
  declare low?: Low[];

  static grid: GridOptions = { columns: 6 };
  static cardSize = 3;

  static styles = [
    KitCard.styles,
    css`
      .row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 6px 0;
        color: var(--primary-text-color);
      }
      .shelf {
        color: var(--secondary-text-color);
        margin-left: 6px;
      }
      .actions {
        display: flex;
        justify-content: flex-end;
        padding: 0 8px 8px;
      }
    `,
  ];

  protected header() {
    return this.config?.title ? String(this.config.title) : "Running low";
  }

  protected async firstHass() {
    const shelves: Shelf[] = await loadShelves(this);
    this.low = shelves.flatMap((shelf) =>
      Object.entries(shelf.jars)
        .filter(([, count]) => count <= 1)
        .map(([jar, count]) => ({ jar, shelf: shelf.name, count })),
    );
  }

  private open() {
    history.pushState(null, "", "/pantry");
    window.dispatchEvent(new CustomEvent("location-changed"));
  }

  protected renderContent() {
    if (!this.low) return html`<div class="content">…</div>`;
    return html`<div class="content">
        ${this.low.map(
          (item) =>
            html`<div class="row">
              <span>${item.jar}<span class="shelf">${item.shelf}</span></span>
              <wa-badge variant=${item.count ? "warning" : "danger"} appearance="filled-outlined"
                >${item.count ? "1 left" : "empty"}</wa-badge
              >
            </div>`,
        )}
      </div>
      <div class="actions">
        <ha-button appearance="plain" size="small" @click=${this.open}>Open Pantry</ha-button>
      </div>`;
  }
}
