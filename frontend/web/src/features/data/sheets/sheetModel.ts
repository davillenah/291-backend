/** The sheet of an organization as the editor handles it: the frame, the pens, the text heights and the title block element by element (what `/data/sheet-settings/{format}` serves and takes).
 *  Pure functions: moving, measuring and changing elements; nothing here draws or calls the server. All measures are mm; the elements of the title block are measured from its upper left corner. */
export type Pen = "cut" | "frame" | "zone" | "outline" | "cell" | "fine";
export const PENS: Pen[] = ["cut", "frame", "zone", "outline", "cell", "fine"];
export type Kind = "line" | "rect" | "text" | "symbol" | "logo";
export type Group = "line" | "txt" | "var" | "rojo";
export type Anchor = "start" | "middle" | "end";

export interface SheetElement {
  id: string; kind: Kind; group?: Group;
  x1?: number; y1?: number; x2?: number; y2?: number;                       // line
  x?: number; y?: number; w?: number; h?: number;                            // rect, logo and text (x, y: the baseline point; h: the capital height)
  pen?: Pen | null; lw?: number;                                             // a role of the pens; `lw`: own width of a rect (a line's own width is `w`)
  text?: string; anchor?: Anchor; bold?: boolean; key?: string; rot?: number;      // text
  svg?: string; dx?: number; dy?: number;                                    // symbol
  slot?: "provider" | "client"; label?: string; lx?: number; ly?: number; lh?: number;   // logo
}

export interface SheetConfig {
  frame: { margin_left: number; margin: number; strip: number };
  pens: Record<Pen, number>;
  text: { coordinates: number; block: number };
  block: { width: number; height: number; modifications_height: number; elements: SheetElement[] };
}

export type Box = [number, number, number, number];
export interface Geometry { size: [number, number]; zone: Box; block: Box; modifications: Box; block_size: [number, number, number] }
export interface SheetView { format: string; custom: boolean; config: SheetConfig; standard: SheetConfig; geometry: Geometry; svg: string }

/** The fields of the title block that a text can show (`{key}` is replaced by the value of the sheet when it is drawn). */
export const FIELD_KEYS = ["formato", "proy_fecha", "proy_nombre", "ver_fecha", "ver_nombre", "val_fecha", "val_nombre", "empresa", "empresa_cuit", "empresa_email", "empresa_web", "cliente", "cliente_cuit",
  "cliente_email", "cliente_web", "proyecto", "descripcion", "ubicacion", "tipo_plano", "denominacion", "denominacion_2", "escala", "reemplaza", "reemplazado_por", "plano_n", "pagina", "estado", "revision"];

const r2 = (v: number) => Math.round(v * 100) / 100;
export const snap = (v: number, step = 0.5): number => r2(Math.round(v / step) * step);

export function moveElement(e: SheetElement, dx: number, dy: number): SheetElement {
  switch (e.kind) {
    case "line": return { ...e, x1: r2((e.x1 ?? 0) + dx), y1: r2((e.y1 ?? 0) + dy), x2: r2((e.x2 ?? 0) + dx), y2: r2((e.y2 ?? 0) + dy) };
    case "symbol": return { ...e, dx: r2((e.dx ?? 0) + dx), dy: r2((e.dy ?? 0) + dy) };
    case "logo": return { ...e, x: r2((e.x ?? 0) + dx), y: r2((e.y ?? 0) + dy), lx: r2((e.lx ?? 0) + dx), ly: r2((e.ly ?? 0) + dy) };
    default: return { ...e, x: r2((e.x ?? 0) + dx), y: r2((e.y ?? 0) + dy) };
  }
}

export function moveEndpoint(e: SheetElement, which: 1 | 2, x: number, y: number): SheetElement {
  return which === 1 ? { ...e, x1: snap(x), y1: snap(y) } : { ...e, x2: snap(x), y2: snap(y) };
}

/** The place an element takes (mm in the block), for its hit area and its selection box. A text is measured by its height: a glyph is about 0,55 of the font size wide, the font size is height / 0,72. */
export function bboxOf(e: SheetElement): { x: number; y: number; w: number; h: number } {
  if (e.kind === "line") {
    const x = Math.min(e.x1 ?? 0, e.x2 ?? 0), y = Math.min(e.y1 ?? 0, e.y2 ?? 0);
    return { x, y, w: Math.abs((e.x2 ?? 0) - (e.x1 ?? 0)), h: Math.abs((e.y2 ?? 0) - (e.y1 ?? 0)) };
  }
  if (e.kind === "text") {
    const h = e.h ?? 2, font = h / 0.72, w = Math.max(textPlain(e.text ?? "").length, 1) * font * 0.55;
    const left = e.anchor === "middle" ? (e.x ?? 0) - w / 2 : e.anchor === "end" ? (e.x ?? 0) - w : e.x ?? 0;
    return { x: left, y: (e.y ?? 0) - h, w, h: h * 1.3 };
  }
  if (e.kind === "symbol") return { x: (e.dx ?? 0), y: (e.dy ?? 0), w: 0, h: 0 };
  return { x: e.x ?? 0, y: e.y ?? 0, w: e.w ?? 0, h: e.h ?? 0 };
}

/** What a person reads of a text: without the bold markup, with the entities written out. */
export const textPlain = (s: string): string => s.replace(/<\/?tspan(?: font-weight="bold")?>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, "&");
/** What goes back to the sheet from what a person typed: `&` and `<` as entities (the bold markup of the standard texts is kept apart: a text with it is edited as it is). */
export const textMarkup = (s: string): string => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
export const hasMarkup = (s: string): boolean => /<tspan/.test(s);

export function nextId(elements: SheetElement[]): string {
  const used = elements.map((e) => /^n(\d+)$/.exec(e.id)?.[1]).filter(Boolean).map(Number);
  return "n" + ((used.length ? Math.max(...used) : 0) + 1);
}

export function newElement(kind: "line" | "rect" | "text", at: [number, number], id: string): SheetElement {
  const [x, y] = at;
  if (kind === "line") return { id, kind, group: "line", x1: snap(x), y1: snap(y), x2: snap(x + 20), y2: snap(y), pen: "cell" };
  if (kind === "rect") return { id, kind, group: "line", x: snap(x), y: snap(y), w: 20, h: 8, pen: "cell" };
  return { id, kind, group: "txt", x: snap(x), y: snap(y), text: "TEXTO", h: 2, anchor: "start", bold: false, key: "", rot: 0 };
}

const mapElements = (c: SheetConfig, fn: (els: SheetElement[]) => SheetElement[]): SheetConfig => ({ ...c, block: { ...c.block, elements: fn(c.block.elements) } });
export const withElement = (c: SheetConfig, id: string, patch: Partial<SheetElement>): SheetConfig => mapElements(c, (els) => els.map((e) => (e.id === id ? { ...e, ...patch } : e)));
export const replaceElement = (c: SheetConfig, el: SheetElement): SheetConfig => mapElements(c, (els) => els.map((e) => (e.id === el.id ? el : e)));
export const withoutElement = (c: SheetConfig, id: string): SheetConfig => mapElements(c, (els) => els.filter((e) => e.id !== id));
export const addElement = (c: SheetConfig, el: SheetElement): SheetConfig => mapElements(c, (els) => [...els, el]);

/** A copy of an element a little to the side (10 % of its size, 2 mm at least), with its own id. */
export function duplicateElement(c: SheetConfig, id: string): { config: SheetConfig; id: string | null } {
  const found = c.block.elements.find((e) => e.id === id);
  if (!found) return { config: c, id: null };
  const nid = nextId(c.block.elements);
  return { config: addElement(c, { ...moveElement(found, 2, 2), id: nid }), id: nid };
}

/** The same height for every text of a group at once (the fixed texts of the title block, or the values). Texts that are not in the group are left as they are. */
export const withTextHeights = (c: SheetConfig, group: Group, h: number): SheetConfig =>
  mapElements(c, (els) => els.map((e) => (e.kind === "text" && (e.group ?? "var") === group ? { ...e, h } : e)));

export const configEqual = (a: SheetConfig, b: SheetConfig): boolean => JSON.stringify(a) === JSON.stringify(b);

/** The width of an element's stroke in mm: its own, else that of its role. */
export function penWidth(e: SheetElement, pens: Record<Pen, number>): number {
  const own = e.kind === "line" ? (e as { w?: number }).w : e.lw;
  return own ?? pens[e.pen ?? (e.kind === "rect" ? "outline" : "cell")];
}

/** A line has its own width in `w`, which a rect uses for its size: the editor says which it is editing. */
export const ownWidthKey = (e: SheetElement): "w" | "lw" => (e.kind === "line" ? "w" : "lw");

export function setPenRole(c: SheetConfig, id: string, role: Pen | null): SheetConfig {
  return mapElements(c, (els) => els.map((e) => {
    if (e.id !== id) return e;
    const { lw, ...rest } = e;
    return e.kind === "line" ? { ...rest, w: undefined, pen: role } as SheetElement : { ...rest, pen: role } as SheetElement;      // a role replaces the own width
  }));
}

/** Where, on the sheet, a point of the title block is: the block hangs from the corner of the useful zone. */
export const onSheet = (g: Geometry, p: [number, number]): [number, number] => [g.block[0] + p[0], g.block[1] + p[1]];

/** The place a symbol takes (mm in the block, without its own offset): the extremes of the numbers that place its shapes. */
export function symbolBox(markup: string): { x: number; y: number; w: number; h: number } {
  const doc = new DOMParser().parseFromString(`<svg xmlns="http://www.w3.org/2000/svg">${markup.replace(/\{pen\}/g, "0.2")}</svg>`, "image/svg+xml");
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const add = (x: number, y: number, r = 0) => { if (Number.isFinite(x) && Number.isFinite(y)) { x0 = Math.min(x0, x - r); y0 = Math.min(y0, y - r); x1 = Math.max(x1, x + r); y1 = Math.max(y1, y + r); } };
  const n = (el: Element, k: string) => parseFloat(el.getAttribute(k) ?? "");
  doc.querySelectorAll("*").forEach((el) => {
    const pts = (el.getAttribute("points") ?? "").trim().split(/[\s,]+/).map(Number);
    for (let i = 0; i + 1 < pts.length; i += 2) add(pts[i], pts[i + 1]);
    if (el.hasAttribute("cx")) add(n(el, "cx"), n(el, "cy"), n(el, "r") || 0);
    if (el.hasAttribute("x1")) { add(n(el, "x1"), n(el, "y1")); add(n(el, "x2"), n(el, "y2")); }
    if (el.hasAttribute("width")) add(n(el, "x") || 0, n(el, "y") || 0), add((n(el, "x") || 0) + n(el, "width"), (n(el, "y") || 0) + n(el, "height"));
  });
  return Number.isFinite(x0) ? { x: x0, y: y0, w: x1 - x0, h: y1 - y0 } : { x: 0, y: 0, w: 0, h: 0 };
}

export type Edge = "left" | "top" | "right" | "bottom" | "strip";

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/** The margin or the strip a person gets by dragging an edge of the frame to a point of the sheet (mm): the left edge is the filing margin; the other three share one margin; the inner edge is the strip. */
export function dragFrame(edge: Edge, at: [number, number], size: [number, number], frame: SheetConfig["frame"]): Partial<SheetConfig["frame"]> {
  const [x, y] = at;
  switch (edge) {
    case "left": return { margin_left: clamp(snap(x, 1), 0, 60) };
    case "top": return { margin: clamp(snap(y, 1), 0, 60) };
    case "right": return { margin: clamp(snap(size[0] - x, 1), 0, 60) };
    case "bottom": return { margin: clamp(snap(size[1] - y, 1), 0, 60) };
    default: return { strip: clamp(snap(x - frame.margin_left, 1), 0, 12) };
  }
}
