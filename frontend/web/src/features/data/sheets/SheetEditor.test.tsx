import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "@epc/ui";
import { ElementInspector, GeneralInspector } from "./Inspector";
import SheetEditor from "./SheetEditor";
import { SheetConfig, SheetElement } from "./sheetModel";

const config = (): SheetConfig => ({
  frame: { margin_left: 25, margin: 10, strip: 5 }, pens: { cut: 0.1, frame: 1, zone: 0.5, outline: 0.8, cell: 0.4, fine: 0.2 }, text: { coordinates: 3.5, block: 2 },
  block: { width: 175, height: 51, modifications_height: 21.5, elements: [
    { id: "e01", kind: "rect", group: "line", x: 0, y: 0, w: 175, h: 51, pen: "outline" },
    { id: "e02", kind: "text", group: "txt", x: 1.4, y: 7.35, text: "PROYECTADO POR:", h: 2, anchor: "start", bold: true, key: "" },
  ] },
});
const VIEW = { format: "A1", custom: false, config: config(), standard: config(), svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 841 594"></svg>', geometry: { size: [841, 594], zone: [30, 15, 826, 579], block: [651, 528, 826, 579], modifications: [651, 506, 826, 528], block_size: [175, 51, 21.5] } };

let calls: { url: string; method: string; body?: string }[] = [];
function reply(body: unknown, status = 200) {
  return Promise.resolve({ ok: status < 400, status, headers: { get: () => "application/json" }, json: () => Promise.resolve(body), text: () => Promise.resolve(JSON.stringify(body)) });
}

beforeEach(() => {
  calls = [];
  vi.stubGlobal("fetch", vi.fn((url: string, init?: RequestInit) => {
    calls.push({ url, method: init?.method ?? "GET", body: init?.body as string | undefined });
    if (url.endsWith("/sheet-settings")) return reply({ formats: ["A0", "A1", "A2", "A3", "A4"].map((f) => ({ format: f, custom: false })), style: {} });
    if (url.includes("/preview")) return reply({ ...VIEW, config: JSON.parse(init!.body as string).config });
    if (init?.method === "PUT") return reply({ ...VIEW, custom: true, config: JSON.parse(init.body as string).config });
    return reply(VIEW);
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const wrap = (ui: React.ReactElement) => render(<I18nProvider>{ui}</I18nProvider>);

describe("the inspector of an element", () => {
  it("changes the height of a text and its field", () => {
    const el = config().block.elements[1];
    const patches: Partial<SheetElement>[] = [];
    wrap(<ElementInspector el={el} pens={config().pens} onChange={(p) => patches.push(p)} onRole={() => undefined} onDelete={() => undefined} onDuplicate={() => undefined} />);
    const h = screen.getByRole("spinbutton", { name: /altura|height/i });
    fireEvent.change(h, { target: { value: "2.6" } });
    expect(patches).toContainEqual({ h: 2.6 });
    fireEvent.change(screen.getByRole("combobox", { name: /campo|field/i }), { target: { value: "proyecto" } });
    expect(patches).toContainEqual({ key: "proyecto", text: "{proyecto}" });
  });

  it("types a text with its entities and does not send half a number", () => {
    const patches: Partial<SheetElement>[] = [];
    wrap(<ElementInspector el={config().block.elements[1]} pens={config().pens} onChange={(p) => patches.push(p)} onRole={() => undefined} onDelete={() => undefined} onDuplicate={() => undefined} />);
    fireEvent.change(screen.getByRole("textbox", { name: /contenido|content/i }), { target: { value: "A & B" } });
    expect(patches).toContainEqual({ text: "A &amp; B" });
    const before = patches.length;
    fireEvent.change(screen.getByRole("spinbutton", { name: /altura|height/i }), { target: { value: "" } });
    expect(patches).toHaveLength(before);
  });
});

describe("the measures of the whole sheet", () => {
  it("changes a pen and the height of the texts of the title block", () => {
    const out: SheetConfig[] = [];
    wrap(<GeneralInspector config={config()} onChange={(c) => out.push(c)} />);
    fireEvent.change(screen.getByRole("spinbutton", { name: /recuadro|frame/i }), { target: { value: "1.4" } });
    expect(out[0].pens.frame).toBe(1.4);
    fireEvent.change(screen.getByRole("spinbutton", { name: /márgenes|other margins|otros/i }), { target: { value: "12" } });
    expect(out[1].frame.margin).toBe(12);
    fireEvent.click(screen.getByRole("button", { name: /aplicar a los rótulos fijos|apply to the fixed/i }));
    expect(out[2].block.elements[1]).toMatchObject({ h: 2 });
  });
});

describe("the sheet editor", () => {
  it("starts on the norm, keeps what is added and sends the whole configuration when saved", async () => {
    wrap(<SheetEditor write />);
    await waitFor(() => expect(screen.getByRole("button", { name: /agregar texto|add text/i })).toBeTruthy());
    expect(screen.getAllByText(/norma iram|iram norm/i).length).toBeGreaterThan(0);
    const save = screen.getByRole("button", { name: /^guardar$|^save$/i }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);                                                  // nothing changed yet
    fireEvent.click(screen.getByRole("button", { name: /agregar texto|add text/i }));
    expect(save.disabled).toBe(false);
    await waitFor(() => expect(calls.some((c) => c.url.includes("/preview"))).toBe(true));      // the picture follows
    fireEvent.click(save);
    await waitFor(() => expect(calls.some((c) => c.method === "PUT")).toBe(true));
    const sent = JSON.parse(calls.find((c) => c.method === "PUT")!.body!).config as SheetConfig;
    expect(sent.block.elements).toHaveLength(3);
    expect(sent.block.elements[2]).toMatchObject({ id: "n1", kind: "text", text: "TEXTO" });
    expect(calls.find((c) => c.method === "PUT")!.url).toContain("/data/sheet-settings/A1");
  });

  it("does not offer the changes to someone who may only read", async () => {
    wrap(<SheetEditor write={false} />);
    await waitFor(() => expect(screen.getAllByText(/norma iram|iram norm/i).length).toBeGreaterThan(0));
    expect(screen.queryByRole("button", { name: /agregar texto|add text/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /^guardar$|^save$/i })).toBeNull();
  });
});
