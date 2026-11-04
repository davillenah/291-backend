import type { CatalogDoc } from "@epc/ui";

/** What a requirement ticks from the catalog of its discipline. A document brings what it comes after (a unifilar its calculation memo); one that is unticked takes with it what comes after it; a system is ticked or unticked whole. */

/** The picks with everything they come after, in the order of the catalog. */
export function closure(docs: CatalogDoc[], picked: string[]): string[] {
  const by = new Map(docs.map((d) => [d.key, d]));
  const need = new Set<string>();
  const add = (key: string) => {
    if (need.has(key) || !by.has(key)) return;
    need.add(key);
    by.get(key)!.after.forEach(add);
  };
  picked.forEach(add);
  return docs.filter((d) => need.has(d.key)).map((d) => d.key);
}

/** The picks without `keys` and without what comes after them, however far. */
export function without(docs: CatalogDoc[], picked: string[], keys: string[]): string[] {
  const gone = new Set(keys);
  let grew = true;
  while (grew) {
    grew = false;
    for (const d of docs) if (!gone.has(d.key) && d.after.some((a) => gone.has(a))) { gone.add(d.key); grew = true; }
  }
  return picked.filter((k) => !gone.has(k));
}

export const tick = (docs: CatalogDoc[], picked: string[], key: string, on: boolean) => (on ? closure(docs, [...picked, key]) : without(docs, picked, [key]));

/** A whole system (lighting, receptacles...): all its documents with what they come after, or all of them out. */
export function tickSystem(docs: CatalogDoc[], picked: string[], system: string, on: boolean): string[] {
  const keys = docs.filter((d) => d.system === system).map((d) => d.key);
  return on ? closure(docs, [...picked, ...keys]) : without(docs, picked, keys);
}

/** Whether every document of the system is ticked (a system without documents is not). */
export const systemOn = (docs: CatalogDoc[], picked: string[], system: string) => {
  const keys = docs.filter((d) => d.system === system).map((d) => d.key);
  return keys.length > 0 && keys.every((k) => picked.includes(k));
};
