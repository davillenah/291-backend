import { describe, expect, it } from "vitest";
import { rowsOf, switchRequest } from "./CatalogSwitches";

const LAYERS = { layers: { "sld.diagram": { name: "DIAGRAMA", on: true }, "plan.HVAC": { name: "", on: false } } };
const SOLUTIONS = { solutions: { s1: { name: { es: "Uno", en: "One" }, enabled: true, when: {}, chain: [] }, s2: { enabled: false, when: {}, chain: [] } }, add_ons: { a1: { name: { es: "Extra" }, when: {}, chain: [] } } };
const LUMINAIRES = { default: { l1: { name: { es: "Panel", en: "Panel" }, kind: "interior", lamps: 1 }, l2: { name: { es: "Tira" }, kind: "interior", lamps: 2 } }, luminaires: { l1: { name: { es: "Panel" } } } };

describe("the catalogs of a project: what is on and how it is turned on or off", () => {
  it("lists the layers with their state", () => {
    expect(rowsOf("layers", LAYERS, "es")).toEqual([
      { id: "sld.diagram", label: "DIAGRAMA", sub: "sld", on: true },
      { id: "plan.HVAC", label: "HVAC", sub: "plan", on: false },
    ]);
  });

  it("lists the solutions and the add-ons, enabled unless they say they are not", () => {
    const rows = rowsOf("solutions", SOLUTIONS, "es");
    expect(rows.map((r) => [r.id, r.label, r.on])).toEqual([["solutions:s1", "Uno", true], ["solutions:s2", "s2", false], ["add_ons:a1", "Extra", true]]);
  });

  it("lists what the organization offers of luminaires, on where it is in force", () => {
    expect(rowsOf("luminaires", LUMINAIRES, "es").map((r) => [r.id, r.label, r.on])).toEqual([["l1", "Panel", true], ["l2", "Tira", false]]);
  });

  it("turns a layer off with only its switch", () => {
    expect(switchRequest("layers", LAYERS, "sld.diagram", false).body).toEqual({ layers: { "sld.diagram": { on: false } } });
  });

  it("turns a solution off sending its part whole, the rest as it was", () => {
    const body = switchRequest("solutions", SOLUTIONS, "solutions:s1", false).body as any;
    expect(Object.keys(body)).toEqual(["solutions"]);
    expect(body.solutions.s1.enabled).toBe(false);
    expect(body.solutions.s2).toEqual(SOLUTIONS.solutions.s2);
  });

  it("turns a luminaire off with its switch and on with the entry as the organization has it", () => {
    expect(switchRequest("luminaires", LUMINAIRES, "l1", false).body).toEqual({ luminaires: { l1: { disabled: true } } });
    expect(switchRequest("luminaires", LUMINAIRES, "l2", true).body).toEqual({ luminaires: { l2: LUMINAIRES.default.l2 } });
  });
});
