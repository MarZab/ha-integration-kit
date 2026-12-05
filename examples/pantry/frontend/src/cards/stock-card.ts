// Pantry's stock card: how many jars there are, and how full the shelves are.

import "@home-assistant/webawesome/dist/components/icon/icon.js";
import "@home-assistant/webawesome/dist/components/progress-bar/progress-bar.js";
import { mdiArchiveOutline } from "@mdi/js";
import { css, html } from "lit";

import { type CardConfig, type GridOptions, KitCard } from "../kit/kit-card.js";
import { jarCount, loadShelves, type Shelf } from "./shelves.js";

/** Jars the shelves hold when full. */
const SPACE = 30;

export class StockCard extends KitCard<CardConfig> {
  static properties = { shelves: { state: true } };
  declare shelves?: Shelf[];

  static grid: GridOptions = { columns: 6 };
  static cardSize = 2;

  static styles = [
    KitCard.styles,
    css`
      .top {
        display: flex;
        align-items: center;
        gap: 16px;
      }
      wa-icon {
        font-size: 28px;
        color: var(--primary-color);
        background: color-mix(in srgb, var(--primary-color) 12%, transparent);
        border-radius: 50%;
        padding: 10px;
      }
      .total {
        font-size: 28px;
        font-weight: 500;
        color: var(--primary-text-color);
        line-height: 1.1;
      }
      .label,
      .space {
        color: var(--secondary-text-color);
      }
      .space {
        display: flex;
        justify-content: space-between;
        margin: 16px 0 6px;
      }
      wa-progress-bar {
        --track-height: 6px;
      }
    `,
  ];

  protected async firstHass() {
    this.shelves = await loadShelves(this);
  }

  protected renderContent() {
    if (!this.shelves) return html`<div class="content">…</div>`;
    const total = this.shelves.reduce((sum, shelf) => sum + jarCount(shelf), 0);
    const full = Math.round((100 * total) / SPACE);
    return html`<div class="content">
      <div class="top">
        <wa-icon .path=${mdiArchiveOutline} label="Pantry"></wa-icon>
        <div>
          <div class="total">${total} jars</div>
          <div class="label">on ${this.shelves.length} shelves</div>
        </div>
      </div>
      <div class="space"><span>Shelf space</span><span>${full}% full</span></div>
      <wa-progress-bar value=${full} label="Shelf space"></wa-progress-bar>
    </div>`;
  }
}
