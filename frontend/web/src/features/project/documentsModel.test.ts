import { describe, expect, it } from "vitest";
import type { CatalogDoc } from "@epc/ui";
import { closure, systemOn, tick, tickSystem, without } from "./documentsModel";

const d = (key: string, system: string, after: string[] = []): CatalogDoc => ({ key, system, type: "PLN", es: key, en: key, format: "dxf", tool: "files", group: "drawings", after });
const DOCS = [d("load", "general"), d("memo", "general", ["load"]), d("sld", "general", ["memo"]), d("trunk", "general", ["memo"]), d("lg_calc", "lighting"), d("lg_plan", "lighting", ["lg_calc"]), d("lg_trays", "lighting", ["trunk", "lg_plan"])];

describe("what a requirement ticks from the catalog", () => {
  it("brings what a document comes after, in the order of the catalog", () => {
    expect(closure(DOCS, ["sld"])).toEqual(["load", "memo", "sld"]);
    expect(closure(DOCS, ["lg_trays"])).toEqual(["load", "memo", "trunk", "lg_calc", "lg_plan", "lg_trays"]);
  });
  it("takes out what comes after a document that is unticked", () => {
    expect(without(DOCS, ["load", "memo", "sld", "trunk"], ["memo"])).toEqual(["load"]);
    expect(tick(DOCS, ["load", "memo", "sld"], "sld", false)).toEqual(["load", "memo"]);
    expect(tick(DOCS, [], "sld", true)).toEqual(["load", "memo", "sld"]);
  });
  it("ticks and unticks a system whole, with the trunk it needs", () => {
    const on = tickSystem(DOCS, [], "lighting", true);
    expect(on).toEqual(["load", "memo", "trunk", "lg_calc", "lg_plan", "lg_trays"]);
    expect(systemOn(DOCS, on, "lighting")).toBe(true);
    expect(tickSystem(DOCS, on, "lighting", false)).toEqual(["load", "memo", "trunk"]);                 // the trunk stays: the system was what hung from it
    expect(systemOn(DOCS, [], "lighting")).toBe(false);
  });
});
