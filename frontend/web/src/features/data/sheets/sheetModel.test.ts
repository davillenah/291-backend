import { describe, expect, it } from "vitest";
import { addElement, dragFrame, bboxOf, configEqual, symbolBox, duplicateElement, moveElement, moveEndpoint, newElement, nextId, onSheet, penWidth, setPenRole, SheetConfig, snap, textMarkup, textPlain, withElement, withoutElement, withTextHeights } from "./sheetModel";

const config = (): SheetConfig => ({
  frame: { margin_left: 25, margin: 10, strip: 5 }, pens: { cut: 0.1, frame: 1, zone: 0.5, outline: 0.8, cell: 0.4, fine: 0.2 }, text: { coordinates: 3.5, block: 2 },
  block: { width: 175, height: 51, modifications_height: 21.5, elements: [
    { id: "e01", kind: "rect", group: "line", x: 0, y: 0, w: 175, h: 51, pen: "outline" },
    { id: "e02", kind: "line", group: "line", x1: 0, y1: 17, x2: 175, y2: 17, pen: "cell" },
    { id: "e03", kind: "text", group: "txt", x: 1.4, y: 7.35, text: "PROYECTADO POR:", h: 2, anchor: "start", bold: true, key: "" },
    { id: "e04", kind: "text", group: "var", x: 32, y: 7.35, text: "{proy_fecha}", h: 2, anchor: "middle", key: "proy_fecha" },
    { id: "e05", kind: "logo", slot: "provider", x: 77, y: 1, w: 22, h: 14, label: "LOGO EMPRESA", lx: 88, ly: 8.6, lh: 2 },
    { id: "e06", kind: "symbol", group: "line", svg: "<circle cx=\"1\" cy=\"1\" r=\"1\"/>", pen: "fine", dx: 0, dy: 0 },
  ] },
});

describe("moving and measuring the elements of the title block", () => {
  it("snaps to half a millimetre", () => {
    expect(snap(10.3)).toBe(10.5);
    expect(snap(10.2)).toBe(10);
    expect(snap(-0.26)).toBe(-0.5);
  });

  it("moves each kind of element as a whole", () => {
    const [rect, line, , , logo, symbol] = config().block.elements;
    expect(moveElement(line, 3, -2)).toMatchObject({ x1: 3, y1: 15, x2: 178, y2: 15 });
    expect(moveElement(rect, 1, 1)).toMatchObject({ x: 1, y: 1, w: 175 });
    expect(moveElement(logo, 2, 0)).toMatchObject({ x: 79, lx: 90 });                      // the box and its legend go together
    expect(moveElement(symbol, 1.5, 2)).toMatchObject({ dx: 1.5, dy: 2 });
  });

  it("moves one end of a line and leaves the other", () => {
    const line = moveEndpoint(config().block.elements[1], 2, 100.2, 30.4);
    expect(line).toMatchObject({ x1: 0, y1: 17, x2: 100, y2: 30.5 });
  });

  it("measures the place of an element, a text by its height and its anchor", () => {
    const [rect, line, label, value] = config().block.elements;
    expect(bboxOf(rect)).toEqual({ x: 0, y: 0, w: 175, h: 51 });
    expect(bboxOf(line)).toEqual({ x: 0, y: 17, w: 175, h: 0 });
    const left = bboxOf(label), middle = bboxOf(value);
    expect(left.x).toBe(1.4);
    expect(left.y).toBeCloseTo(7.35 - 2);
    expect(middle.x).toBeLessThan(32);                                                    // centred on its point
    expect(middle.x + middle.w).toBeGreaterThan(32);
  });

  it("puts a point of the title block on the sheet from the corner of the useful zone", () => {
    expect(onSheet({ size: [841, 594], zone: [30, 15, 826, 579], block: [651, 528, 826, 579], modifications: [651, 506, 826, 528], block_size: [175, 51, 21.5] }, [10, 5])).toEqual([661, 533]);
  });
});

describe("changing the configuration", () => {
  it("changes, adds, duplicates and removes an element without touching the others or the original", () => {
    const c = config();
    const thicker = withElement(c, "e02", { y1: 20, y2: 20 });
    expect(thicker.block.elements[1]).toMatchObject({ y1: 20 });
    expect(c.block.elements[1].y1).toBe(17);
    const added = addElement(c, newElement("text", [10.2, 5], "n1"));
    expect(added.block.elements).toHaveLength(7);
    expect(added.block.elements[6]).toMatchObject({ kind: "text", x: 10, y: 5, text: "TEXTO" });
    expect(nextId(added.block.elements)).toBe("n2");
    const copy = duplicateElement(c, "e02");
    expect(copy.id).toBe("n1");
    expect(copy.config.block.elements.find((e) => e.id === "n1")).toMatchObject({ x1: 2, y1: 19 });
    expect(withoutElement(c, "e03").block.elements.map((e) => e.id)).not.toContain("e03");
    expect(duplicateElement(c, "nothing").id).toBeNull();
  });

  it("gives all the texts of a group the same height", () => {
    const c = withTextHeights(config(), "txt", 1.6);
    expect(c.block.elements.filter((e) => e.kind === "text").map((e) => e.h)).toEqual([1.6, 2]);
  });

  it("reads the width of a stroke from the element or from its role, and a role replaces the own width", () => {
    const c = withElement(config(), "e02", { w: 0.9 } as never);
    expect(penWidth(c.block.elements[1], c.pens)).toBe(0.9);
    expect(penWidth(c.block.elements[0], c.pens)).toBe(0.8);
    const back = setPenRole(c, "e02", "fine");
    expect(penWidth(back.block.elements[1], back.pens)).toBe(0.2);
  });

  it("knows an unchanged configuration", () => {
    expect(configEqual(config(), config())).toBe(true);
    expect(configEqual(config(), withElement(config(), "e01", { w: 174 }))).toBe(false);
  });
});

describe("the text a person edits", () => {
  it("shows plain text and gives back the entities", () => {
    expect(textPlain('<tspan font-weight="bold">CUIT:</tspan> {empresa_cuit}')).toBe("CUIT: {empresa_cuit}");
    expect(textPlain("Q&amp;A &lt;3")).toBe("Q&A <3");
    expect(textMarkup("Q&A <3")).toBe("Q&amp;A &lt;3");
    expect(textPlain(textMarkup("a & b < c"))).toBe("a & b < c");
  });
});

describe("symbols", () => {
  it("measures the place of the shapes of a symbol", () => {
    const box = symbolBox('<polygon points="6,36 11,35 11,41 6,40"/><circle cx="16" cy="38" r="2.6"/><line x1="5" y1="38" x2="20.8" y2="38"/>');
    expect(box.x).toBe(5);
    expect(box.y).toBeCloseTo(35);
    expect(box.x + box.w).toBeCloseTo(20.8);
    expect(box.y + box.h).toBeCloseTo(41);
    expect(symbolBox("")).toEqual({ x: 0, y: 0, w: 0, h: 0 });
  });
});

describe("dragging the frame", () => {
  const frame = { margin_left: 25, margin: 10, strip: 5 };
  it("sets the filing margin, the shared margin and the strip from the point the edge is dragged to", () => {
    expect(dragFrame("left", [30.4, 300], [841, 594], frame)).toEqual({ margin_left: 30 });
    expect(dragFrame("top", [400, 14.6], [841, 594], frame)).toEqual({ margin: 15 });
    expect(dragFrame("right", [826.2, 300], [841, 594], frame)).toEqual({ margin: 15 });
    expect(dragFrame("bottom", [400, 579], [841, 594], frame)).toEqual({ margin: 15 });
    expect(dragFrame("strip", [33, 300], [841, 594], frame)).toEqual({ strip: 8 });
  });
  it("does not go off the sheet or past what the engine accepts", () => {
    expect(dragFrame("left", [-20, 0], [841, 594], frame)).toEqual({ margin_left: 0 });
    expect(dragFrame("top", [0, 400], [841, 594], frame)).toEqual({ margin: 60 });
    expect(dragFrame("strip", [300, 0], [841, 594], frame)).toEqual({ strip: 12 });
  });
});
