// Pantry's dashboard card, for the documentation's screenshots (tools/screenshots.py): one
// shelf's jars, the shelf chosen in Home Assistant's form editor.

import { css, html } from "lit";

import {
  type CardConfig,
  configForm,
  type ConfigForm,
  type GridOptions,
  KitCard,
} from "../kit/kit-card.js";
import type { HomeAssistant } from "../kit/types.js";

export interface ShelfConfig extends CardConfig {
  shelf: string;
  title?: string;
}

interface Jar {
  name: string;
  count: number;
}

const SHELVES = [
  { value: "jams", label: "Jams" },
  { value: "spices", label: "Spices" },
  { value: "pickles", label: "Pickles" },
];

const TEXTS = {
  en: { shelf: "Shelf", shelf_helper: "Its jars are shown", title: "Title" },
};

// --8<-- [start:card]
export class ShelfCard extends KitCard<ShelfConfig> {
  static properties = { jars: { state: true }, shelfName: { state: true } };
  declare jars?: Jar[];
  declare shelfName?: string | null;

  // --8<-- [start:size]
  static grid: GridOptions = { columns: 6, rows: 3, min_rows: 2 };
  static cardSize = 3;
  // --8<-- [end:size]

  static styles = [
    KitCard.styles,
    css`
      .jar {
        display: flex;
        justify-content: space-between;
        padding: 4px 0;
        color: var(--primary-text-color);
      }
      .count {
        font-weight: 500;
      }
      .empty {
        color: var(--error-color);
      }
    `,
  ];

  // --8<-- [start:config]
  static assertConfig(config: CardConfig): void {
    if (typeof config.shelf !== "string") throw new Error("shelf: the shelf's id, such as jams");
  }

  static getStubConfig(_hass?: HomeAssistant): Record<string, unknown> {
    return { shelf: "jams" };
  }
  // --8<-- [end:config]

  // --8<-- [start:form]
  static getConfigForm(): ConfigForm {
    return configForm(
      [
        {
          name: "shelf",
          required: true,
          selector: { select: { options: SHELVES, mode: "dropdown" } },
        },
        { name: "title", selector: { text: {} } },
      ],
      TEXTS,
      ShelfCard.assertConfig,
    );
  }
  // --8<-- [end:form]

  // --8<-- [start:content]
  protected async firstHass() {
    const result = await this.callWS<{ name: string | null; jars: Jar[] }>({
      type: "pantry/jars",
      shelf: this.config!.shelf,
    });
    this.shelfName = result.name;
    this.jars = result.jars;
  }

  protected header(): string | undefined {
    return this.config?.title ?? this.shelfName ?? undefined;
  }

  protected renderContent() {
    if (!this.jars) return html`<div class="content">…</div>`;
    return html`<div class="content">
      ${this.jars.map(
        (jar) =>
          html`<div class="jar">
            <span>${jar.name}</span>
            <span class="count ${jar.count ? "" : "empty"}">${jar.count}</span>
          </div>`,
      )}
    </div>`;
  }
  // --8<-- [end:content]
}
// --8<-- [end:card]
