import { describe, expect, it } from "vitest";
import { layersHidden, NOTE_LAYERS, notesHidden } from "./planPrefs";

describe("the annotations of the architectural plan", () => {
  it("are all hidden in every discipline but architecture", () => {
    expect(notesHidden("electrica_BT", [])).toEqual(NOTE_LAYERS);
    expect(notesHidden("hvac", ["ARQ-COTAS"])).toEqual(NOTE_LAYERS);
  });

  it("are taken out of a plan shown as an SVG together with every other architecture layer the person hid", () => {
    expect(layersHidden("arquitectura", ["ARQ-FONDO", "ARQ-MUROS", "ELEC"])).toEqual(["ARQ-FONDO", "ARQ-MUROS"]);
    expect(layersHidden("electrica_BT", ["ARQ-FONDO", "ARQ-COTAS"])).toEqual([...NOTE_LAYERS, "ARQ-FONDO"]);
  });

  it("are seen in architecture, except the layers the person hid", () => {
    expect(notesHidden("arquitectura", [])).toEqual([]);
    expect(notesHidden("arquitectura", ["ARQ-EJES", "ELEC"])).toEqual(["ARQ-EJES"]);
  });
});
