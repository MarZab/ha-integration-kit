// What Pantry's overview cards read: every shelf the user may see, with its jars.

import type { KitCard } from "../kit/kit-card.js";

export interface Shelf {
  id: string;
  name: string;
  jars: Record<string, number>;
}

export async function loadShelves(card: KitCard): Promise<Shelf[]> {
  return (await card.callWS<{ shelves: Shelf[] }>({ type: "pantry/shelves" })).shelves;
}

export function jarCount(shelf: Shelf): number {
  return Object.values(shelf.jars).reduce((sum, n) => sum + n, 0);
}
