// Pantry's dashboard cards. Home Assistant loads this module on every page of its frontend
// (_kit/cards.py), so it only registers the cards.

import { ChartCard } from "./cards/chart-card.js";
import { LowCard } from "./cards/low-card.js";
import { StockCard } from "./cards/stock-card.js";
// --8<-- [start:register]
import { ShelfCard } from "./cards/shelf-card.js";
import { registerCard } from "./kit/kit-card.js";

registerCard({
  type: "pantry-shelf-card",
  element: ShelfCard,
  name: "Pantry shelf",
  description: "The jars on one shelf.",
  preview: true,
});
// --8<-- [end:register]

registerCard({
  type: "pantry-stock-card",
  element: StockCard,
  name: "Pantry stock",
  description: "How many jars there are, and how full the shelves are.",
  preview: true,
});

registerCard({
  type: "pantry-chart-card",
  element: ChartCard,
  name: "Pantry jars per shelf",
  description: "The jars on each shelf, as bars.",
  preview: true,
});

registerCard({
  type: "pantry-low-card",
  element: LowCard,
  name: "Pantry running low",
  description: "Empty and nearly empty jars.",
  preview: true,
});
