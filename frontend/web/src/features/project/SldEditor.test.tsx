import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "@epc/ui";
import SldEditor, { layoutOf, parseSvg, translateOf } from "./SldEditor";

const SVG = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 841 594" onload="alert(1)"><script>alert(2)</script>
<g id="dibujo"><g data-block="all"><line x1="0" y1="0" x2="10" y2="0"/>
<g data-circuit="C01"><g class="sym" data-sid="lv_mccb_basic" data-tag="C01" data-idx="0"><rect data-id="c01" x="0" y="0" width="5" height="5"/></g><g class="sym" data-sid="lv_cable_run" data-tag="C01" data-idx="cable"><rect data-id="cable01" x="0" y="20" width="5" height="5"/></g></g>
<g data-circuit="C02" transform="translate(40.00,0)"><rect data-id="c02" x="0" y="0" width="5" height="5"/></g>
<g data-circuit="C01"><rect data-id="c01-out" x="0" y="50" width="5" height="5"/></g>
</g></g></svg>`;
const BOARD = { id: "tgbt", file: "TGBT", name: "TGBT", voltage_v: 380, system: "TN-S", icc_ka: 10, circuits: 2, supplied_from: "", supply_tag: "", state: "idle" };
const calls: { method: string; url: string; body: string }[] = [];
let pending: { n: number; at: string; kind: string; summary: string; message: string; commit: string }[] = [];
const DETAIL = { input: { board: {}, circuits: [{ tag: "C01", cable_type: "tetra_sep", method: "", insulation: "", material: "", kind: "auto", length_m: 30 }] }, options: { cable_types: ["tetra_sep", "tetra_inc"], methods: ["B1", "B2", "C"], insulations: ["pvc", "xlpe"], materials: ["cu", "al"], kinds: ["auto", "mcb", "mccb"] } };

function reply(body: unknown) {
  return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: () => Promise.resolve(body), text: () => Promise.resolve(typeof body === "string" ? body : JSON.stringify(body)) });
}

beforeEach(() => {
  calls.length = 0;
  pending = [];
  vi.stubGlobal("fetch", vi.fn((url: string, init?: RequestInit) => {
    calls.push({ method: init?.method ?? "GET", url, body: String(init?.body ?? "") });
    if (url.includes("/engineering/svg")) return reply(SVG);
    if (url.includes("/sld/typicals") && init?.method !== "POST") return reply([{ id: "group-differential", name: { es: "Grupo: 1 diferencial + termomagnéticas", en: "Group" }, count: 10, max: 40, load: 2.2, unit: "kW", length_m: 15, group: true }]);
    if (url.includes("/sld/symbols")) return reply([{ id: "lv_mccb_lsig_drawout", name_es: "MCCB con unidad LSIG extraíble", name_en: "MCCB LSIG drawout", tags: ["MCCB", "LSIG"] }, { id: "lv_mcb", name_es: "Termomagnética", name_en: "MCB", tags: [] }]);
    if (url.includes("/sld/history/undo")) { const last = pending.pop(); return reply({ undone: last, left: pending.length }); }
    if (url.includes("/sld/history/confirm")) { const n = pending.length; pending = []; return reply({ confirmed: n, commit: "ab12cd3" }); }
    if (url.includes("/sld/history")) return reply({ pending, done: [{ n: 1, at: "2026-11-05", kind: "typical", summary: "Added C06", message: "Reserva pedida por el cliente", commit: "" }], git: true });
    if (url.includes("/sld/boards")) return reply([BOARD]);
    if (url.includes("/sld?board=")) return reply(DETAIL);
    if (url.includes("/sld/status")) return reply({ state: "done", outputs: [], log: [] });
    return reply({});
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const show = (canWrite = true) => render(<I18nProvider><SldEditor client="ACME" code="P-1" path="electrical/PQ-01/drawings/svg/SLD_TGBT.svg" name="SLD_TGBT" canWrite={canWrite} /></I18nProvider>);
const piece = (id: string) => document.querySelector(`[data-id="${id}"]`) as Element;
const group = (id: string) => piece(id).closest("g[data-circuit]") as Element;

describe("the helpers of the editor", () => {
  it("reads the translation of a group and where everything is", () => {
    const svg = parseSvg(SVG)!;
    expect(translateOf(svg.querySelector('g[data-circuit="C02"]'))).toEqual([40, 0]);
    expect(translateOf(null)).toEqual([0, 0]);
    expect(layoutOf(svg)).toEqual({ all: [0, 0], circuits: { C01: [0, 0], C02: [40, 0] } });
  });

  it("keeps nothing that could run from the file", () => {
    const svg = parseSvg(SVG)!;
    expect(svg.querySelector("script")).toBeNull();
    expect(svg.hasAttribute("onload")).toBe(false);
    expect(parseSvg("not an svg")).toBeNull();
  });
});

describe("moving a single-line diagram by hand", () => {
  it("drags a circuit sideways (all its pieces) and saves the positions, then draws the diagram again", async () => {
    show();
    await waitFor(() => expect(piece("c01")).toBeTruthy());
    expect((screen.getByText("Aplicar y dibujar") as HTMLButtonElement).disabled).toBe(true);                 // nothing moved yet
    fireEvent.mouseDown(piece("c01"), { button: 0, clientX: 100, clientY: 50 });
    fireEvent.mouseMove(screen.getByLabelText("SLD_TGBT"), { clientX: 130, clientY: 90 });
    fireEvent.mouseUp(screen.getByLabelText("SLD_TGBT"));
    expect(group("c01").getAttribute("transform")).toBe("translate(30.00,0.00)");
    expect(group("c01-out").getAttribute("transform")).toBe("translate(30.00,0.00)");                  // the two pieces of the circuit go together
    expect(group("c02").getAttribute("transform")).toBe("translate(40.00,0)");                         // the others stay
    fireEvent.click(screen.getByText("Aplicar y dibujar"));
    await waitFor(() => expect(calls.some((c) => c.url.includes("/sld/generate"))).toBe(true));
    const put = calls.find((c) => c.method === "PUT")!;
    expect(put.url).toContain("/sld/layout?board=tgbt");
    expect(JSON.parse(put.body)).toEqual({ all: [0, 0], circuits: { C01: [30, 0], C02: [40, 0] } });
    expect(calls.find((c) => c.url.includes("/sld/generate"))!.url).toContain("diagrams=sld");
    expect(await screen.findByText(/dibujó de nuevo/)).toBeTruthy();
  });

  it("moves the whole set in both directions when that is what is chosen", async () => {
    show();
    await waitFor(() => expect(piece("c01")).toBeTruthy());
    fireEvent.click(screen.getByText("Mover conjunto"));
    fireEvent.mouseDown(piece("c01"), { button: 0, clientX: 0, clientY: 0 });
    fireEvent.mouseMove(screen.getByLabelText("SLD_TGBT"), { clientX: -20, clientY: 15 });
    fireEvent.mouseUp(screen.getByLabelText("SLD_TGBT"));
    expect((document.querySelector("g[data-block]") as Element).getAttribute("transform")).toBe("translate(-20.00,15.00)");
    expect(group("c01").getAttribute("transform")).toBeNull();                                         // the circuits did not move on their own
  });

  it("goes back to where it was when it is cancelled", async () => {
    show();
    await waitFor(() => expect(piece("c01")).toBeTruthy());
    fireEvent.mouseDown(piece("c01"), { button: 0, clientX: 0, clientY: 0 });
    fireEvent.mouseMove(screen.getByLabelText("SLD_TGBT"), { clientX: 25, clientY: 0 });
    fireEvent.mouseUp(screen.getByLabelText("SLD_TGBT"));
    fireEvent.click(screen.getByText("Cancelar"));
    await waitFor(() => expect(group("c01").getAttribute("transform")).toBeNull());
    expect(calls.some((c) => c.method === "PUT")).toBe(false);
  });

  it("only shows the diagram to someone who cannot write", async () => {
    show(false);
    await waitFor(() => expect(piece("c01")).toBeTruthy());
    expect(screen.queryByText("Aplicar y dibujar")).toBeNull();
    fireEvent.mouseDown(piece("c01"), { button: 0, clientX: 0, clientY: 0 });
    fireEvent.mouseMove(screen.getByLabelText("SLD_TGBT"), { clientX: 25, clientY: 0 });
    expect(group("c01").getAttribute("transform")).toBeNull();
  });

  it("adds a standardized circuit from the drawing and has everything calculated again", async () => {
    show();
    await waitFor(() => expect(piece("c01")).toBeTruthy());
    fireEvent.click(screen.getByText("+ Circuito típico"));
    expect(await screen.findByText("Grupo: 1 diferencial + termomagnéticas")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Cantidad"), { target: { value: "4" } });
    fireEvent.click(screen.getByText("Agregar y calcular"));
    await waitFor(() => expect(calls.some((c) => c.url.includes("/sld/generate"))).toBe(true));
    const post = calls.find((c) => c.method === "POST" && c.url.includes("/sld/typicals"))!;
    expect(JSON.parse(post.body)).toMatchObject({ id: "group-differential", count: 4, lang: "es" });
    expect(calls.find((c) => c.url.includes("/sld/generate"))!.url).toContain("refresh=true");          // the calculation, the memo and the diagram, from what the board has now
    expect(await screen.findByText(/se calculó y se dibujó/)).toBeTruthy();
  });

  it("selects the device clicked (it does not move it) and changes its symbol", async () => {
    show();
    await waitFor(() => expect(piece("c01")).toBeTruthy());
    fireEvent.mouseDown(piece("c01"), { button: 0, clientX: 5, clientY: 5 });
    fireEvent.mouseUp(screen.getByLabelText("SLD_TGBT"));                                                // a click: no movement
    expect(await screen.findByText("lv_mccb_basic")).toBeTruthy();
    expect(group("c01").getAttribute("transform")).toBeNull();                                           // clicking does not move anything
    expect(document.querySelector("g.sym.sel")).toBeTruthy();                                            // the selected device is marked in the drawing
    fireEvent.change(screen.getByLabelText("Buscar símbolo"), { target: { value: "lsig" } });
    expect(screen.queryByText(/Termomagnética/)).toBeNull();                                           // the list is filtered
    fireEvent.change(screen.getByLabelText("Símbolo nuevo"), { target: { value: "lv_mccb_lsig_drawout" } });
    fireEvent.click(screen.getByText("Cambiar", { selector: "button" }));
    await waitFor(() => expect(calls.some((c) => c.url.includes("/sld/generate"))).toBe(true));
    const put = calls.find((c) => c.method === "PUT" && c.url.includes("/sld/symbol"))!;
    expect(JSON.parse(put.body)).toEqual({ circuit: "C01", index: 0, had: "lv_mccb_basic", symbol: "lv_mccb_lsig_drawout" });
  });

  it("opens a menu with the right button and puts the diagram alone, without the sheet", async () => {
    show();
    await waitFor(() => expect(piece("c01")).toBeTruthy());
    fireEvent.contextMenu(piece("c01"), { clientX: 40, clientY: 40 });
    expect(await screen.findByRole("menuitem", { name: "Cambiar símbolo" })).toBeTruthy();
    expect(screen.getByRole("menuitem", { name: "+ Circuito típico" })).toBeTruthy();
    fireEvent.click(screen.getByRole("menuitem", { name: "Solo esquema" }));
    await waitFor(() => expect(document.querySelector(".sldcanvas.bare")).toBeTruthy());
    expect(screen.getByLabelText("SLD_TGBT").className).toContain("bare");
  });

  it("zooms with the wheel and moves the view dragging the background", async () => {
    show();
    await waitFor(() => expect(piece("c01")).toBeTruthy());
    const svg = document.querySelector("svg")!;
    expect(svg.getAttribute("viewBox")).toBe("0 0 841 594");
    fireEvent.wheel(screen.getByLabelText("SLD_TGBT"), { deltaY: -100, clientX: 0, clientY: 0 });
    await waitFor(() => expect(svg.getAttribute("viewBox")).not.toBe("0 0 841 594"));
    const zoomed = svg.getAttribute("viewBox");
    fireEvent.mouseDown(svg, { button: 0, clientX: 100, clientY: 100 });
    fireEvent.mouseMove(screen.getByLabelText("SLD_TGBT"), { clientX: 140, clientY: 100 });
    fireEvent.mouseUp(screen.getByLabelText("SLD_TGBT"));
    await waitFor(() => expect(svg.getAttribute("viewBox")).not.toBe(zoomed));
    expect(calls.some((c) => c.method === "PUT")).toBe(false);                                        // moving the view saves nothing
  });

  it("undoes the last change, and confirms the pending ones with a message like a commit", async () => {
    pending = [{ n: 1, at: "t", kind: "symbol", summary: "Changed the symbol of C01", message: "", commit: "" }, { n: 2, at: "t", kind: "typical", summary: "Added C06", message: "", commit: "" }];
    show();
    await waitFor(() => expect(piece("c01")).toBeTruthy());
    const undo = await screen.findByText("Deshacer");
    await waitFor(() => expect((undo as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(undo);
    await waitFor(() => expect(calls.some((c) => c.url.includes("/sld/history/undo"))).toBe(true));
    await waitFor(() => expect(calls.some((c) => c.url.includes("/sld/generate"))).toBe(true));                    // the drawing is made again with what is left
    fireEvent.click(await screen.findByText(/Confirmar cambios/, { selector: "button" }));
    expect(await screen.findByText("Changed the symbol of C01")).toBeTruthy();                                    // what is going to be confirmed is listed
    const ok = screen.getAllByText("Confirmar cambios", { selector: "button" }).pop()!;
    expect((ok as HTMLButtonElement).disabled).toBe(true);                                                         // a message is needed
    fireEvent.change(screen.getByLabelText(/¿Qué cambiaste y por qué/), { target: { value: "Se cambia la protección por pedido del cliente" } });
    expect(screen.getByText(/se hace un commit/)).toBeTruthy();                                                      // the project works with git
    fireEvent.click(ok);
    await waitFor(() => expect(calls.some((c) => c.url.includes("/sld/history/confirm"))).toBe(true));
    expect(JSON.parse(calls.find((c) => c.url.includes("/sld/history/confirm"))!.body)).toEqual({ message: "Se cambia la protección por pedido del cliente" });
    expect(await screen.findByText(/git ab12cd3/)).toBeTruthy();
  });

  it("lists the confirmed changes in the history", async () => {
    show();
    await waitFor(() => expect(piece("c01")).toBeTruthy());
    fireEvent.click(await screen.findByText("Historial"));
    expect(await screen.findByText("Reserva pedida por el cliente")).toBeTruthy();
  });

  it("edits the cable of a circuit by clicking it and has everything calculated again", async () => {
    show();
    await waitFor(() => expect(piece("c01")).toBeTruthy());
    fireEvent.mouseDown(piece("cable01"), { button: 0, clientX: 5, clientY: 5 });
    fireEvent.mouseUp(screen.getByLabelText("SLD_TGBT"));
    const method = (await screen.findByLabelText("Método de instalación")) as HTMLSelectElement;
    expect(Array.from(method.options).map((o) => o.value)).toEqual(["", "B1", "B2", "C"]);
    fireEvent.change(method, { target: { value: "B2" } });
    fireEvent.change(screen.getByLabelText("Largo (m)"), { target: { value: "45" } });
    fireEvent.click(screen.getByText("Cambiar", { selector: "button" }));
    await waitFor(() => expect(calls.some((c) => c.url.includes("/sld/generate"))).toBe(true));
    const put = calls.find((c) => c.method === "PUT" && c.url.includes("/sld/circuit"))!;
    expect(JSON.parse(put.body)).toMatchObject({ circuit: "C01", method: "B2", length_m: 45, cable_type: "tetra_sep", kind: "auto" });
  });
});
