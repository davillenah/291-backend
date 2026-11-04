import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "@epc/ui";
import Documents from "./Documents";

const doc = (key: string, es: string, tool: string, after: string[] = []) => ({ key, system: "general", type: "CAL", es, en: es, format: "pdf", tool, group: "calculation", after });
const CATALOG = { electrical: { code: "E", systems: [{ key: "general", code: "GN", es: "General", en: "General" }], documents: [doc("calc_memo", "Memoria de cálculo", "memos"), doc("sld", "Diagrama unifilar", "sld", ["calc_memo"]), doc("tray_plan", "Plano troncal", "layout"), doc("load_analysis", "Análisis de cargas y demanda", "loads")] } };
const row = (id: string, docKey: string, name: string, status = "planned", blocked: { name: string }[] = []) => ({ id, code: "P-" + id, name, discipline: "electrical", format: "pdf", revision: "Rev 00", status, due: "", doc: docKey, requirement: "REQ-001", downloadable: false, overdue: false, formats: [], doc_type: "other", subject: name, order: 1, after: [], blocked_by: blocked });
const ROWS = [row("ENT-001", "calc_memo", "Memoria de cálculo", "in_review"), row("ENT-002", "sld", "Diagrama unifilar", "planned", [{ name: "Memoria de cálculo" }]), row("ENT-003", "tray_plan", "Plano troncal"), row("ENT-004", "load_analysis", "Análisis de cargas y demanda")];
const SOURCE = { id: "ENT-001", name: "Memoria de cálculo", kind: "markdown", text: "# Memoria", ready: true, path: "electrical/documents/docs/P-ENT-001.md" };
const puts: string[] = [];
const posts: string[] = [];
const CSV = (board: string) => ["tag;board;circuit;parent;topology", `M-01;${board};M-01;;single`, ""].join("\n");
const ANALYSIS = { id: "ENT-004", name: "Análisis de cargas y demanda", doc: "load_analysis", kind: "csv", text: CSV("TGBT"), ready: false, path: "p.csv" };

beforeEach(() => {
  puts.length = 0;
  posts.length = 0;
  vi.stubGlobal("fetch", vi.fn((url: string, init?: RequestInit) => {
    if (init?.method === "PUT") puts.push(String(init.body));
    if (init?.method === "POST") posts.push(url);
    const body = url.includes("/document-catalog") ? CATALOG : url.includes("/source") ? (url.includes("ENT-004") ? ANALYSIS : url.includes("ENT-003") ? { ...SOURCE, id: "ENT-003", kind: "", text: "", ready: false } : SOURCE) : url.includes("/deliverables") ? ROWS : url.includes("/engineering") ? { diagrams: [], documents: [] } : {};
    return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: () => Promise.resolve(body), text: () => Promise.resolve(JSON.stringify(body)) });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const show = (panel = "") => {
  const calls = { panel: [] as string[], work: [] as string[] };
  render(<I18nProvider><Documents client="ACME" code="P-1" discipline="electrical" canWrite panel={panel} onPanel={(p) => calls.panel.push(p)} onWork={(t) => calls.work.push(t)} /></I18nProvider>);
  return calls;
};

describe("Documents of a discipline: the list, the editor of the one chosen and the bar of tools", () => {
  it("lists only the documents that are enabled and checks the ones that are ready", async () => {
    show();
    await screen.findByText("Plano troncal");
    expect(screen.queryByText("Diagrama unifilar")).toBeNull();                       // it waits for the memo: not shown
    expect(screen.getByText("Memoria de cálculo").closest("button")!.className).toContain("ready");
    expect(screen.queryByText("Formato")).toBeNull();                                  // no format, status, date nor work column
  });

  it("edits the text of the document and saves it, or marks it ready", async () => {
    show();
    const area = (await screen.findByRole("textbox", { name: "Memoria de cálculo" })) as HTMLTextAreaElement;
    expect(area.value).toBe("# Memoria");
    fireEvent.change(area, { target: { value: "# Cargas" } });
    fireEvent.click(screen.getByText("Guardar"));
    await waitFor(() => expect(puts).toEqual([JSON.stringify({ text: "# Cargas" })]));
    fireEvent.click(await screen.findByText("Reabrir"));
    await waitFor(() => expect(puts[1]).toBe(JSON.stringify({ text: "# Cargas", ready: false })));
  });

  it("marks the analysis ready only after the chain of the electrical work was started", async () => {
    show();
    fireEvent.click(await screen.findByText("Análisis de cargas y demanda"));
    fireEvent.click(await screen.findByText("Marcar listo para emitir"));
    await waitFor(() => expect(posts).toEqual(["/api/projects/ACME/P-1/sld/chain"]));
    await waitFor(() => expect(puts).toHaveLength(2));
    expect(puts[1]).toBe(JSON.stringify({ text: CSV("TGBT"), ready: true }));
    expect(await screen.findByText(/se generan|se arman/)).toBeTruthy();
  });

  it("edits a CSV document as a table", async () => {
    show();
    fireEvent.click(await screen.findByText("Análisis de cargas y demanda"));
    const cell = (await screen.findByLabelText("board 1")) as HTMLInputElement;
    fireEvent.change(cell, { target: { value: "TD-1" } });
    fireEvent.click(screen.getByText("Guardar"));
    await waitFor(() => expect(puts[puts.length - 1]).toBe(JSON.stringify({ text: CSV("TD-1") })));
  });

  it("sends a drawing to its own tool", async () => {
    const calls = show();
    fireEvent.click(await screen.findByText("Plano troncal"));
    fireEvent.click(await screen.findByText("Trabajar"));
    expect(calls.work).toEqual(["layout"]);
  });

  it("opens the memos and the files from the bar of tools", async () => {
    const calls = show();
    fireEvent.click(await screen.findByLabelText("Archivos"));
    fireEvent.click(screen.getByLabelText("Memorias"));
    expect(calls.panel).toEqual(["files", "memos"]);
  });

  it("shows the files panel when it is asked for (the links to the files open it)", async () => {
    show("files");
    expect(await screen.findByRole("heading", { name: "Archivos" })).toBeTruthy();
  });
});
