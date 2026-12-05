// Pantry's chart card: the jars on each shelf as bars, drawn with the theme's colours.

import { css, html } from "lit";

import { type CardConfig, type GridOptions, KitCard } from "../kit/kit-card.js";
import { jarCount, loadShelves, type Shelf } from "./shelves.js";

export class ChartCard extends KitCard<CardConfig> {
  static properties = { shelves: { state: true } };
  declare shelves?: Shelf[];

  static grid: GridOptions = { columns: 6 };
  static cardSize = 3;

  static styles = [
    KitCard.styles,
    css`
      .row {
        display: grid;
        grid-template-columns: 72px 1fr 24px;
        align-items: center;
        gap: 12px;
        padding: 6px 0;
        color: var(--primary-text-color);
      }
      .track {
        height: 10px;
        border-radius: 5px;
        background: var(--divider-color);
        overflow: hidden;
      }
      .bar {
        height: 100%;
        border-radius: 5px;
        background: var(--primary-color);
      }
      .count {
        text-align: right;
        font-weight: 500;
      }
    `,
  ];

  protected header() {
    return this.config?.title ? String(this.config.title) : "Jars per shelf";
  }

  protected async firstHass() {
    this.shelves = await loadShelves(this);
  }

  protected renderContent() {
    if (!this.shelves) return html`<div class="content">…</div>`;
    const most = Math.max(1, ...this.shelves.map(jarCount));
    return html`<div class="content">
      ${this.shelves.map((shelf) => {
        const count = jarCount(shelf);
        return html`<div class="row">
          <span>${shelf.name}</span>
          <div class="track"><div class="bar" style="width: ${(100 * count) / most}%"></div></div>
          <span class="count">${count}</span>
        </div>`;
      })}
    </div>`;
  }
}
