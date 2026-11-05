import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "@epc/ui";
import SldEditor, { layoutOf, parseSvg, translateOf } from "./SldEditor";

const SVG = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 841 594" onload="alert(1)"><script>alert(2)</script>
<g id="dibujo"><g data-block="all"><line x1="0" y1="0" x2="10" y2="0"/>
<g data-circuit="C01"><rect data-id="c01" x="0" y="0" width="5" height="5"/></g>
<g data-circuit="C02" transform="translate(40.00,0)"><rect data-id="c02" x="0" y="0" width="5" height="5"/></g>
<g data-circuit="C01"><rect data-id="c01-out" x="0" y="50" width="5" height="5"/></g>
</g></g></svg>`;
const BOARD = { id: "tgbt", file: "TGBT", name: "TGBT", voltage_v: 380, system: "TN-S", icc_ka: 10, circuits: 2, supplied_from: "", supply_tag: "", state: "idle" };
const calls: { method: string; url: string; body: string }[] = [];

function reply(body: unknown) {
  return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: () => Promise.resolve(body), text: () => Promise.resolve(typeof body === "string" ? body : JSON.stringify(body)) });
}

beforeEach(() => {
  calls.length = 0;
  vi.stubGlobal("fetch", vi.fn((url: string, init?: RequestInit) => {
    calls.push({ method: init?.method ?? "GET", url, body: String(init?.body ?? "") });
    if (url.includes("/engineering/svg")) return reply(SVG);
    if (url.includes("/sld/boards")) return reply([BOARD]);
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
    expect((screen.getByText("Guardar") as HTMLButtonElement).disabled).toBe(true);                 // nothing moved yet
    fireEvent.mouseDown(piece("c01"), { button: 0, clientX: 100, clientY: 50 });
    fireEvent.mouseMove(screen.getByLabelText("SLD_TGBT"), { clientX: 130, clientY: 90 });
    fireEvent.mouseUp(screen.getByLabelText("SLD_TGBT"));
    expect(group("c01").getAttribute("transform")).toBe("translate(30.00,0.00)");
    expect(group("c01-out").getAttribute("transform")).toBe("translate(30.00,0.00)");                  // the two pieces of the circuit go together
    expect(group("c02").getAttribute("transform")).toBe("translate(40.00,0)");                         // the others stay
    fireEvent.click(screen.getByText("Guardar"));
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
    expect(screen.queryByText("Guardar")).toBeNull();
    fireEvent.mouseDown(piece("c01"), { button: 0, clientX: 0, clientY: 0 });
    fireEvent.mouseMove(screen.getByLabelText("SLD_TGBT"), { clientX: 25, clientY: 0 });
    expect(group("c01").getAttribute("transform")).toBeNull();
  });
});
